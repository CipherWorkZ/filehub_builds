import os
from uuid import uuid4
from flask import Blueprint, request, render_template, redirect, url_for, session, flash, current_app
from services.auth import verify_local_login, init_oidc, process_oidc_login
from services.db import engine
from sqlalchemy import text

auth_bp = Blueprint("auth", __name__, template_folder="../templates")

# OIDC provider will be initialized when app starts
oidc = None

def init_auth(app):
    global oidc
    oidc = init_oidc(app)

# -------------------------
# Settings check helpers
# -------------------------

def is_oidc_enabled() -> bool:
    """Check if OIDC is enabled in DB settings."""
    with engine.begin() as conn:
        row = conn.execute(
            text("SELECT value FROM settings WHERE key='auth.oidc.enabled'")
        ).scalar()
    return str(row).lower() in ("1", "true", "yes")

def is_oidc_auto_flow() -> bool:
    """Check if OIDC auto-flow is enabled in DB settings."""
    with engine.begin() as conn:
        row = conn.execute(
            text("SELECT value FROM settings WHERE key='auth.oidc.auto.flow'")
        ).scalar()
    return str(row).lower() in ("1", "true", "yes")

# -------------------------
# Login
# -------------------------

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        # Local login flow
        username = request.form.get("username")
        password = request.form.get("password")

        if not username or not password:
            flash("Missing username or password", "error")
            return render_template("login.html", oidc_enabled=is_oidc_enabled())

        user, error = verify_local_login(username, password)
        if error:
            flash(error, "error")
            return render_template("login.html", oidc_enabled=is_oidc_enabled())

        # Save session
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session["is_admin"] = user["is_admin"]

        return redirect(url_for("dashboard.dashboard"))

    # --- GET request ---
    if is_oidc_enabled() and is_oidc_auto_flow():
        # Auto-redirect to Authentik if auto flow is enabled
        return redirect(url_for("auth.oidc_login"))

    # Otherwise, render login page (with OIDC button if enabled)
    return render_template("login.html", oidc_enabled=is_oidc_enabled())

# -------------------------
# OIDC Login
# -------------------------

@auth_bp.route("/oidc/login")
def oidc_login():
    nonce = uuid4().hex
    session["oidc_nonce"] = nonce
    redirect_uri = url_for("auth.oidc_callback", _external=True)
    return oidc.authorize_redirect(redirect_uri, nonce=nonce)

@auth_bp.route("/oidc/callback")
def oidc_callback():
    token = oidc.authorize_access_token()
    nonce = session.pop("oidc_nonce", None)
    userinfo = oidc.parse_id_token(token, nonce=nonce)

    user, error = process_oidc_login(token, userinfo)
    if error:
        flash(error, "error")
        return redirect(url_for("auth.login"))

    session["user_id"] = user["id"]
    session["username"] = user["username"]
    session["is_admin"] = user["is_admin"]

    return redirect(url_for("dashboard.dashboard"))

# -------------------------
# Logout
# -------------------------

@auth_bp.get("/logout")
def logout():
    session.clear()
    flash("You have been logged out locally", "info")
    return redirect(url_for("auth.logged_out"))

@auth_bp.get("/logged-out")
def logged_out():
    issuer = current_app.config.get("OIDC_ISSUER")
    oidc_logout_url = None
    if issuer:
        oidc_logout_url = f"{issuer}/logout?post_logout_redirect_uri={url_for('auth.login', _external=True)}"
    return render_template("logged_out.html", oidc_logout_url=oidc_logout_url)
