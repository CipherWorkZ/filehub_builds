from functools import wraps
from flask import session, redirect, url_for, abort, current_app
from sqlalchemy import text
from argon2 import PasswordHasher, exceptions as argon_exc
from services.db import engine
from authlib.integrations.flask_client import OAuth

ph = PasswordHasher()

# -------------------------
# Helper: fetch setting from DB
# -------------------------
def get_setting(key: str, default=None):
    with engine.begin() as conn:
        row = conn.execute(
            text("SELECT value FROM settings WHERE key = :k"),
            {"k": key},
        ).scalar()
    return row if row is not None else default


# -------------------------
# Local Auth
# -------------------------
def verify_local_login(username: str, password: str):
    """Return user dict if local credentials valid, else None (with reason)."""
    with engine.begin() as conn:
        row = conn.execute(
            text("""
            SELECT u.id, u.username, u.is_admin, u.is_active, i.password_hash
            FROM users u
            JOIN identities i ON u.id = i.user_id
            WHERE u.username = :username
              AND i.provider = 'local'
            """),
            {"username": username},
        ).first()

        if not row:
            return None, "Invalid username or password"

        if not row.is_active:
            return None, "Your account has been disabled. Please contact your administrator."

        try:
            ph.verify(row.password_hash, password)
        except argon_exc.VerifyMismatchError:
            return None, "Invalid username or password"

        return {"id": row.id, "username": row.username, "is_admin": row.is_admin}, None


# -------------------------
# OIDC Auth (Authentik)
# -------------------------
def init_oidc(app):
    """Initialize OIDC provider for Authentik using DB settings (DB = source of truth)."""
    def _norm(v):
        return v.strip() if isinstance(v, str) else v

    enabled = str(get_setting("auth.oidc.enabled", "false")).lower().strip() in ("1", "true", "yes")
    if not enabled:
        app.logger.info("OIDC disabled in settings")
        return None

    client_id      = _norm(get_setting("auth.oidc.client.id"))
    client_secret  = _norm(get_setting("auth.oidc.client.secret"))
    issuer         = _norm(get_setting("auth.oidc.issuer"))
    username_claim = _norm(get_setting("auth.oidc.username.claim", "preferred_username")) or "preferred_username"
    groups_claim   = _norm(get_setting("auth.oidc.groups.claim", "groups")) or "groups"
    auto_flow = str(get_setting("auth.oidc.auto.flow", "false")).lower().strip() in ("1", "true", "yes")
    app.config["OIDC_AUTO_FLOW"] = auto_flow

    # Log what we actually read (secret masked)
    app.logger.info(f"OIDC settings → issuer={issuer!r}, client_id={client_id!r}, username_claim={username_claim!r}, groups_claim={groups_claim!r}")

    # Validate early (common cause: whitespace / wrong value)
    missing = [n for n, v in (("issuer", issuer), ("client_id", client_id), ("client_secret", client_secret)) if not v]
    if missing:
        app.logger.warning(f"OIDC enabled but missing required setting(s): {', '.join(missing)}")
        return None

    # Authlib client
    oauth = OAuth(app)
    try:
        oidc = oauth.register(
            name="authentik",
            client_id=client_id,
            client_secret=client_secret,
            server_metadata_url=f"{issuer}/.well-known/openid-configuration",
            client_kwargs={"scope": "openid profile email groups"},
        )
    except Exception as e:
        app.logger.exception(f"Failed to register OIDC client with issuer={issuer!r}: {e}")
        return None

    # Stash claims
    app.config["OIDC_USERNAME_CLAIM"] = username_claim
    app.config["OIDC_GROUPS_CLAIM"]   = groups_claim

    app.logger.info("✅ OIDC client registered")
    return oidc

def process_oidc_login(token, userinfo):
    username_claim = current_app.config.get("OIDC_USERNAME_CLAIM", "preferred_username")
    groups_claim   = current_app.config.get("OIDC_GROUPS_CLAIM", "groups")

    username = userinfo.get(username_claim)
    groups = userinfo.get(groups_claim, [])

    if not username:
        return None, "OIDC login failed: no username claim"

    email = userinfo.get("email") or None

    with engine.begin() as conn:
        # ensure "user" group exists
        conn.execute(text("""
            INSERT OR IGNORE INTO groups (name) VALUES ('user')
        """))

        # fetch or create user
        row = conn.execute(
            text("SELECT id, username, is_admin, is_active FROM users WHERE username = :u"),
            {"u": username},
        ).first()

        if not row:
            conn.execute(
                text("""INSERT INTO users (username, email, is_admin, is_active)
                        VALUES (:u, :e, :admin, 1)"""),
                {"u": username, "e": email, "admin": 1 if "admins" in groups else 0},
            )
            row = conn.execute(
                text("SELECT id, username, is_admin, is_active FROM users WHERE username = :u"),
                {"u": username},
            ).first()

        if not row.is_active:
            return None, "Your account has been disabled. Please contact your administrator."

        # get group_id of "user"
        g = conn.execute(text("SELECT id FROM groups WHERE name = 'user'")).first()
        if g:
            conn.execute(text("""
                INSERT OR IGNORE INTO user_groups (user_id, group_id)
                VALUES (:uid, :gid)
            """), {"uid": row.id, "gid": g.id})

    return {"id": row.id, "username": row.username, "is_admin": row.is_admin}, None

# -------------------------
# Decorators
# -------------------------
def login_required(f):
    """Ensure the user is logged in."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    """Ensure user is a system admin."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("auth.login"))
        if not session.get("is_admin", False):
            abort(403, "Forbidden: admin only")
        return f(*args, **kwargs)
    return wrapper
