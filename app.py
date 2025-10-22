import os
from flask import Flask, redirect, request, render_template
from werkzeug.middleware.proxy_fix import ProxyFix
from sqlalchemy import text
from dotenv import dotenv_values
from pathlib import Path
from argon2 import PasswordHasher
from services.db import init_db, engine
from routes.auth import init_auth
from routes.user import user_bp
from routes.group import group_bp
from routes.docs import docs_bp

ph = PasswordHasher()

def sync_settings_from_env(update_existing=False):
    """
    Always check .env vs settings table.
    Insert missing keys, optionally update existing ones.
    """
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.exists():
        print(f"⚠️  .env not found at {env_path}")
        return

    env_data = dotenv_values(str(env_path))
    with engine.begin() as conn:
        existing_keys = {
            row[0] for row in conn.execute(text("SELECT key FROM settings")).fetchall()
        }

        for env_key, env_val in env_data.items():
            if not env_val:
                continue

            setting_key = env_key.lower().replace("_", ".")
            if setting_key in existing_keys:
                if update_existing:
                    conn.execute(
                        text("UPDATE settings SET value=:v WHERE key=:k"),
                        {"k": setting_key, "v": env_val},
                    )
                    print(f"🔄 Updated {setting_key} = {env_val}")
                else:
                    print(f"✅ Kept {setting_key}")
                continue

            conn.execute(
                text("INSERT INTO settings (key, value, updated_by) VALUES (:k, :v, NULL)"),
                {"k": setting_key, "v": env_val},
            )
            print(f"🌱 Inserted {setting_key} = {env_val}")


def seed_settings_from_env():
    """
    Seed settings from ./.env:
      - Insert keys that are missing in DB
      - DO NOT update existing keys
      - DO NOT delete any keys
    DB is the source of truth; .env is bootstrap only.
    """
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.exists():
        print(f"⚠️  .env not found at {env_path} — skipping settings seeding")
        return

    env_data = dotenv_values(str(env_path))
    print(f"📂 Loaded {len(env_data)} keys from {env_path}")

    inserted = 0
    kept = 0

    with engine.begin() as conn:
        existing_keys = {
            row[0] for row in conn.execute(text("SELECT key FROM settings")).fetchall()
        }

        for env_key, env_val in env_data.items():
            if env_val is None or str(env_val).strip() == "":
                continue

            setting_key = env_key.lower().replace("_", ".")
            if setting_key in existing_keys:
                print(f"✅ Kept {setting_key} (already in DB; not overwritten)")
                kept += 1
                continue

            conn.execute(
                text("INSERT INTO settings (key, value, updated_by) VALUES (:k, :v, NULL)"),
                {"k": setting_key, "v": env_val}
            )
            print(f"🌱 Inserted {setting_key} = {env_val}")
            inserted += 1

    print(f"✔️ Settings seeding complete: inserted={inserted}, kept={kept}")


def seed_from_env():
    """
    Full bootstrap seeding from .env:
      - Admin user (if missing)
      - Admin identity/password (if missing)
      - Groups: admins, users (if missing)
      - User → admins group mapping
      - Settings (insert missing keys only)
    Will skip entirely if DB already initialized.
    """
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.exists():
        print(f"⚠️ .env not found at {env_path} — skipping full bootstrap")
        return

    env_data = dotenv_values(str(env_path))
    print(f"📂 Loaded {len(env_data)} keys from {env_path}")

    with engine.begin() as conn:
        # Detect if DB already seeded
        user_exists = conn.execute(text("SELECT 1 FROM users LIMIT 1")).scalar()
        settings_exist = conn.execute(text("SELECT 1 FROM settings LIMIT 1")).scalar()
        if user_exists and settings_exist:
            print("✅ Database already initialized, skipping full bootstrap seeding")
            return

        # --- Admin user ---
        username = env_data.get("ADMIN_USERNAME", "admin")
        email = env_data.get("ADMIN_EMAIL", "admin@local")
        password = env_data.get("ADMIN_PASSWORD", "admin123")

        user_id = conn.execute(
            text("SELECT id FROM users WHERE username=:u"), {"u": username}
        ).scalar()

        if not user_id:
            conn.execute(
                text("""
                    INSERT INTO users (username, email, is_admin, created_at, updated_at)
                    VALUES (:u, :e, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """),
                {"u": username, "e": email},
            )
            user_id = conn.execute(
                text("SELECT id FROM users WHERE username=:u"), {"u": username}
            ).scalar()
            print(f"🌱 Created admin user {username} ({email})")
        else:
            print(f"✅ Admin user {username} already exists")

        # --- Identity (password) ---
        has_identity = conn.execute(
            text("SELECT 1 FROM identities WHERE user_id=:uid"),
            {"uid": user_id}
        ).scalar()
        if not has_identity:
            pw_hash = ph.hash(password)
            conn.execute(
                text("""
                    INSERT INTO identities (user_id, provider, password_hash, password_algo, password_updated_at, created_at)
                    VALUES (:uid, 'local', :pw, 'argon2id', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """),
                {"uid": user_id, "pw": pw_hash},
            )
            print(f"🌱 Added local login for {username}")
        else:
            print(f"✅ Identity already exists for {username}")

        # --- Groups ---
        for g in ["admins", "users"]:
            conn.execute(
                text("""
                    INSERT INTO groups (name, created_at)
                    VALUES (:n, CURRENT_TIMESTAMP)
                    ON CONFLICT(name) DO NOTHING
                """),
                {"n": g},
            )
            print(f"🌱 Ensured group {g}")

        # --- User → admins group ---
        conn.execute(
            text("""
                INSERT OR IGNORE INTO user_groups (user_id, group_id)
                VALUES (:uid, (SELECT id FROM groups WHERE name='admins'))
            """),
            {"uid": user_id},
        )
        print(f"🔗 Linked {username} → admins group")

    # Finally seed settings
    seed_settings_from_env()


def create_app():
    app = Flask(__name__)
    app.secret_key = os.getenv("SECRET_KEY", "devkey")

    # Enable flash messages
    app.config["SESSION_TYPE"] = "filesystem"

    # --- Proxy/SSL mode ---
    proxy_mode = os.getenv("PROXY_MODE", "false").lower() in ("1", "true", "yes")
    if proxy_mode:
        app.config["PREFERRED_URL_SCHEME"] = "https"
        app.config["SESSION_COOKIE_SECURE"] = True
        app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
        app.config["SESSION_COOKIE_HTTPONLY"] = True
        app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)
        print("🔒 Proxy mode ENABLED → forcing HTTPS + secure cookies")
    else:
        print("⚠️ Proxy mode DISABLED → using plain HTTP (dev mode)")

    # Log every incoming request
    @app.before_request
    def log_request_info():
        print(f"➡️ Incoming {request.method} {request.url}")

    # Init DB
    init_db()

    # ✅ Full seeding on first run
    seed_from_env()
    sync_settings_from_env()

    # --- Register blueprints ---
    from routes.auth import auth_bp
    from routes.admin import admin_bp
    from routes.dashboard import dashboard_bp
    from routes.mounts import mounts_bp

    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(group_bp, url_prefix="/admin")
    app.register_blueprint(user_bp, url_prefix="/admin")
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(mounts_bp)
    app.register_blueprint(docs_bp)

    # ✅ Initialize OIDC provider
    init_auth(app)

    # --- Root forwarder ---
    @app.route("/")
    def root_forward():
        print("➡️ Redirecting / → /dashboard")
        return redirect("/dashboard")

    # --- Global 404 handler (serve MkDocs 404.html if available) ---
    @app.errorhandler(404)
    def page_not_found(e):
        return render_template("404.html"), 404

    return app


if __name__ == "__main__":
    app = create_app()
    print("🚀 Flask app started, listening on http://0.0.0.0:8008")
    app.run(host="0.0.0.0", port=8008, debug=True)
else:
    # For gunicorn
    app = create_app()