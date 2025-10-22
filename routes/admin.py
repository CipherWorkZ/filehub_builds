from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify, abort
from services.auth import admin_required
from services.db import engine
from sqlalchemy import text
from datetime import datetime
import os

admin_bp = Blueprint("admin", __name__, template_folder="../templates")

def admin_required(f):
    """Ensure only admin users can access."""
    from functools import wraps
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            flash("Admins only.", "danger")
            return redirect(url_for("dashboard.dashboard"))
        return f(*args, **kwargs)
    return wrapper


# ---------------------------
# Settings
# ---------------------------

def group_settings(rows):
    grouped = {}

    for row in rows:
        key = row["key"].lower()
        # Take prefix before first dot (.) as category
        if "." in key:
            prefix = key.split(".", 1)[0].capitalize()
        else:
            prefix = "Other"

        if prefix not in grouped:
            grouped[prefix] = []
        grouped[prefix].append(row)

    return grouped




@admin_bp.route("/settings", methods=["GET", "POST"])
@admin_required
def settings():
    if request.method == "POST":
        updates = request.form.to_dict()
        now = datetime.utcnow()

        with engine.begin() as conn:
            for key, value in updates.items():
                conn.execute(
                    text("""
                    INSERT INTO settings (key, value, updated_by, updated_at)
                    VALUES (:key, :value, :user_id, :now)
                    ON CONFLICT(key) DO UPDATE SET
                        value = :value,
                        updated_by = :user_id,
                        updated_at = :now
                    """),
                    {"key": key, "value": value, "user_id": session["user_id"], "now": now}
                )

        flash("✅ Settings updated", "success")
        return redirect(url_for("admin.settings"))

    # Fetch and group settings
    with engine.begin() as conn:
        rows = conn.execute(text("SELECT key, value FROM settings ORDER BY key")).mappings().all()

    grouped_settings = group_settings(rows)
    return render_template("admin_settings.html", grouped_settings=grouped_settings)


# ---------------------------
# File browser for host paths
# ---------------------------

BROWSER_ROOT = os.getenv("BROWSER_ROOT", "/")

def _safe_path(p: str) -> str:
    """Ensure path stays under BROWSER_ROOT."""
    root = os.path.abspath(BROWSER_ROOT)
    target = os.path.abspath(p or root)
    if not target.startswith(root):
        return root
    return target


@admin_bp.route("/browse", methods=["GET"])
@admin_required
def browse():
    path = _safe_path(request.args.get("path", BROWSER_ROOT))
    if not os.path.exists(path):
        return jsonify({"error": "Path does not exist"}), 400

    entries = []
    try:
        for entry in os.scandir(path):
            entries.append({
                "name": entry.name,
                "path": entry.path,
                "is_dir": entry.is_dir()
            })
    except PermissionError:
        return jsonify({"error": "Permission denied"}), 403

    entries = sorted(entries, key=lambda e: (not e["is_dir"], e["name"].lower()))
    return jsonify({"cwd": path, "entries": entries})


# ---------------------------
# Mounts
# ---------------------------

@admin_bp.route("/mounts", methods=["GET", "POST"])
@admin_required
def mounts():
    user_id = session.get("user_id")

    with engine.begin() as conn:
        if request.method == "POST":
            name = (request.form.get("name") or "").strip()
            host_path = _safe_path(request.form.get("host_path") or "")
            rel_path = (request.form.get("rel_path") or "").strip()

            if not name or not host_path:
                flash("Name and host path are required.", "warning")
                return redirect(url_for("admin.mounts"))

            if not os.path.exists(host_path):
                flash("Host path does not exist on the server.", "warning")
                return redirect(url_for("admin.mounts"))

            # Insert mount
            sid = None
            try:
                sid = conn.execute(
                    text("""
                        INSERT INTO mounted_storages (name, host_path, rel_path, created_by)
                        VALUES (:name, :host_path, :rel_path, :created_by)
                        RETURNING id
                    """),
                    {"name": name, "host_path": host_path, "rel_path": rel_path or None, "created_by": user_id}
                ).scalar()
            except Exception:
                conn.execute(
                    text("""
                        INSERT INTO mounted_storages (name, host_path, rel_path, created_by, created_at)
                        VALUES (:name, :host_path, :rel_path, :created_by, datetime('now'))
                    """),
                    {"name": name, "host_path": host_path, "rel_path": rel_path or None, "created_by": user_id}
                )
                sid = conn.execute(
                    text("SELECT id FROM mounted_storages WHERE name = :name"),
                    {"name": name}
                ).scalar()

            # Ensure admins group exists
            admins_gid = conn.execute(text("SELECT id FROM groups WHERE name='admins'")).scalar()
            if admins_gid is None:
                admins_gid = conn.execute(
                    text("INSERT INTO groups (name) VALUES ('admins') RETURNING id")
                ).scalar()

            # Grant admins full permissions
            conn.execute(
                text("""
                    INSERT INTO permissions (storage_id, subject_type, subject_id, perms, created_at)
                    VALUES (:sid, 'group', :gid, :perms, CURRENT_TIMESTAMP)
                    ON CONFLICT(storage_id, subject_type, subject_id)
                    DO UPDATE SET perms = :perms, created_at = CURRENT_TIMESTAMP
                """),
                {"sid": sid, "gid": admins_gid, "perms": 15}
            )

            flash("Mount point created and admins granted full access.", "success")
            return redirect(url_for("admin.mounts"))

        rows = conn.execute(text("SELECT * FROM mounted_storages ORDER BY created_at DESC")).mappings().all()

    return render_template("mounts.html", mounts=rows)


# ---------------------------
# Mount permissions
# ---------------------------

@admin_bp.route("/mounts/<int:mount_id>/permissions", methods=["GET", "POST"])
@admin_required
def edit_permissions(mount_id):
    with engine.begin() as conn:
        mount = conn.execute(
            text("SELECT * FROM mounted_storages WHERE id=:id"),
            {"id": mount_id}
        ).mappings().first()

        if not mount:
            abort(404)

        users = conn.execute(
            text("SELECT id, username FROM users ORDER BY username")
        ).mappings().all()
        groups = conn.execute(
            text("SELECT id, name FROM groups ORDER BY name")
        ).mappings().all()

        raw_perms = conn.execute(
            text("SELECT * FROM permissions WHERE storage_id=:id"),
            {"id": mount_id}
        ).mappings().all()

    def perms_to_labels(perms: int) -> str:
        labels = []
        if perms & 1: labels.append("Read")
        if perms & 2: labels.append("Write")
        if perms & 4: labels.append("Delete")
        if perms & 8: labels.append("Admin")
        return ", ".join(labels) if labels else "—"

    perms = [{
        "id": p["id"],
        "subject_type": p["subject_type"],
        "subject_id": p["subject_id"],
        "perms": p["perms"],
        "labels": perms_to_labels(p["perms"])
    } for p in raw_perms]

    users_map = {u["id"]: u["username"] for u in users}
    groups_map = {g["id"]: g["name"] for g in groups}

    return render_template(
        "permissions.html",
        mount=mount,
        users=users,
        groups=groups,
        users_map=users_map,
        groups_map=groups_map,
        perms=perms,
    )
