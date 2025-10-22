from flask import Blueprint, jsonify, session, abort
from sqlalchemy import text
from services.db import engine

utils_bp = Blueprint("utils", __name__)

# --- Admin-only decorator ---
def admin_required(f):
    from functools import wraps
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin", False):
            abort(403)
        return f(*args, **kwargs)
    return wrapper


@utils_bp.route("/api/users")
@admin_required
def list_users():
    """Return all users with IDs (admin only)."""
    with engine.begin() as conn:
        users = conn.execute(
            text("SELECT id, username, email, is_admin FROM users")
        ).mappings().all()
    return jsonify([dict(u) for u in users])


@utils_bp.route("/api/groups")
@admin_required
def list_groups():
    """Return all groups with IDs (admin only)."""
    with engine.begin() as conn:
        groups = conn.execute(
            text("SELECT id, name FROM groups")
        ).mappings().all()
    return jsonify([dict(g) for g in groups])


@utils_bp.route("/api/subjects")
@admin_required
def list_subjects():
    """Return users + groups in one payload (admin only)."""
    with engine.begin() as conn:
        users = conn.execute(
            text("SELECT id, username, 'user' as type FROM users")
        ).mappings().all()
        groups = conn.execute(
            text("SELECT id, name as username, 'group' as type FROM groups")
        ).mappings().all()
    return jsonify({
        "users": [dict(u) for u in users],
        "groups": [dict(g) for g in groups]
    })
