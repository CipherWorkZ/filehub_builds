from flask import Blueprint, render_template, session, redirect, url_for, jsonify
from functools import wraps
from sqlalchemy import text
from services.db import engine
from services.storage_scanner import scan_mount  # ✅ Import scanner

dashboard_bp = Blueprint("dashboard", __name__)


# --- Decorator to require login ---
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return wrapper


@dashboard_bp.route("/dashboard")
@login_required
def dashboard():
    """Main dashboard page showing accessible mounts (stats loaded async)."""
    user_id = session.get("user_id")
    is_admin = session.get("is_admin", False)

    with engine.begin() as conn:
        if is_admin:
            mounts = conn.execute(
                text("SELECT id, name, host_path, rel_path, created_at FROM mounted_storages")
            ).mappings().all()
        else:
            mounts = conn.execute(
                text("""
                    SELECT m.id, m.name, m.host_path, m.rel_path, m.created_at
                    FROM mounted_storages m
                    JOIN permissions p ON p.storage_id = m.id
                    WHERE (
                        (p.subject_type = 'user' AND p.subject_id = :uid)
                        OR (p.subject_type = 'group' AND p.subject_id IN (
                            SELECT group_id FROM user_groups WHERE user_id = :uid
                        ))
                    )
                """),
                {"uid": user_id},
            ).mappings().all()

    # ✅ Convert RowMappings to plain dicts so Jinja/JSON can handle them
    mounts = [dict(m) for m in mounts]

    return render_template(
        "dashboard.html",
        username=session.get("username"),
        is_admin=is_admin,
        mounts=mounts,
    )



# --- API: mount stats ---
@dashboard_bp.route("/api/mounts/<int:mount_id>/stats")
@login_required
def mount_stats(mount_id):
    """Return live stats for a mount (async fetch)."""
    stats = scan_mount(mount_id)
    if not stats:
        return jsonify({"error": "Mount not found"}), 404
    return jsonify(stats)
