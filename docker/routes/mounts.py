import os, shutil
from flask import Blueprint, render_template, request, session, redirect, url_for, flash, abort, send_file, jsonify
from sqlalchemy import text
from functools import wraps

from services.db import engine
from services.permissions import (
    user_has_perm,
    PERM_READ,
    PERM_WRITE,
    PERM_DELETE,
    PERM_ADMIN
)
from services.storage_scanner import scan_mount  # ✅ bring in scanner

mounts_bp = Blueprint("mounts", __name__)


# --- Decorator: require login ---
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return wrapper
# --- API: mount stats ---
@mounts_bp.route("/mounts/<int:mount_id>/stats")
@login_required
def mount_stats(mount_id):
    """Return live stats for a mount (async fetch)."""
    # Ensure user can at least READ the mount
    user_id = session["user_id"]
    if not user_has_perm(user_id, mount_id, PERM_READ):
        abort(403)

    stats = scan_mount(mount_id)
    if not stats:
        return jsonify({"error": "Mount not found"}), 404
    return jsonify(stats)


@mounts_bp.route("/mounts/<int:mount_id>/", defaults={"subpath": ""})
@mounts_bp.route("/mounts/<int:mount_id>/<path:subpath>")
@login_required
def browse_mount(mount_id, subpath):
    """Browse inside a mount point (list directories/files)."""
    user_id = session["user_id"]

    if not user_has_perm(user_id, mount_id, PERM_READ):
        abort(403)

    with engine.begin() as conn:
        mount = conn.execute(
            text("SELECT * FROM mounted_storages WHERE id=:id"),
            {"id": mount_id},
        ).mappings().first()

    if not mount:
        abort(404)

    root = mount["host_path"]
    abs_path = os.path.normpath(os.path.join(root, subpath))

    # Security: prevent escaping root
    if not abs_path.startswith(root):
        abort(403)

    # Directory → list contents
    if os.path.isdir(abs_path):
        entries = []
        for name in os.listdir(abs_path):
            full_path = os.path.join(abs_path, name)
            entries.append({
                "name": name,
                "is_dir": os.path.isdir(full_path),
                "rel_path": os.path.relpath(full_path, root),
            })
        # Pass mount.id to template so we can fetch stats client-side
        return render_template("browse_mount.html", mount=mount, entries=entries, subpath=subpath)

    # File → serve download
    elif os.path.isfile(abs_path):
        return send_file(abs_path, as_attachment=True)

    abort(404)


@mounts_bp.route("/mounts/<int:mount_id>/<path:subpath>/create", methods=["POST"])
@login_required
def create_file_or_folder(mount_id, subpath):
    """Create a file or folder inside the mount."""
    user_id = session["user_id"]
    if not user_has_perm(user_id, mount_id, PERM_WRITE):
        abort(403)

    name = request.form.get("name")
    type_ = request.form.get("type")  # "file" or "folder"

    with engine.begin() as conn:
        mount = conn.execute(
            text("SELECT host_path FROM mounted_storages WHERE id=:id"),
            {"id": mount_id}
        ).scalar()

    abs_path = os.path.normpath(os.path.join(mount, subpath, name))
    if not abs_path.startswith(mount):
        abort(403)

    if type_ == "folder":
        os.makedirs(abs_path, exist_ok=True)
    else:
        open(abs_path, "w").close()

    flash(f"{type_.capitalize()} '{name}' created.", "success")
    return redirect(url_for("mounts.browse_mount", mount_id=mount_id, subpath=subpath))


@mounts_bp.route("/mounts/<int:mount_id>/delete", methods=["POST"])
@login_required
def bulk_delete(mount_id):
    """Delete selected files/folders from a mount."""
    user_id = session["user_id"]
    print("=== [BULK DELETE CALLED] ===")
    print(f"User: {user_id}, Mount: {mount_id}")

    if not user_has_perm(user_id, mount_id, PERM_DELETE):
        print("[PERM CHECK] ❌ User has no delete permission")
        abort(403)
    else:
        print("[PERM CHECK] ✅ User has delete permission")

    selected = request.form.getlist("selected")
    current_subpath = request.form.get("subpath", "")
    print(f"[INPUT] Selected={selected}")
    print(f"[INPUT] Subpath='{current_subpath}'")

    if not selected:
        print("[ACTION] Nothing selected, aborting")
        flash("No items selected for deletion.", "warning")
        return redirect(url_for("mounts.browse_mount", mount_id=mount_id, subpath=current_subpath))

    with engine.begin() as conn:
        mount_root = conn.execute(
            text("SELECT host_path FROM mounted_storages WHERE id=:id"),
            {"id": mount_id}
        ).scalar()

    mount_root = os.path.abspath(mount_root)
    print(f"[MOUNT ROOT] {mount_root}")

    deleted, failed = 0, 0
    for rel in selected:
        abs_path = os.path.abspath(os.path.join(mount_root, rel))
        print(f" -> Resolving: rel='{rel}' => abs='{abs_path}'")

        if not abs_path.startswith(mount_root):
            print(f"    [BLOCKED] Path escape attempt: {abs_path}")
            failed += 1
            continue
        if not os.path.exists(abs_path):
            print(f"    [MISSING] Path does not exist: {abs_path}")
            failed += 1
            continue

        try:
            if os.path.isdir(abs_path):
                print(f"    [DELETE] Directory (recursive): {abs_path}")
                shutil.rmtree(abs_path)
            else:
                print(f"    [DELETE] File: {abs_path}")
                os.remove(abs_path)
            deleted += 1
        except Exception as e:
            print(f"    [ERROR] Failed to delete {abs_path}: {e}")
            failed += 1
            flash(f"Failed to delete {rel}: {e}", "danger")

    print(f"[RESULT] Deleted={deleted}, Failed={failed}")
    print("=== [END BULK DELETE] ===")

    if deleted:
        flash(f"Deleted {deleted} item(s).", "info")
    if failed:
        flash(f"Failed {failed} item(s).", "warning")

    return redirect(url_for("mounts.browse_mount", mount_id=mount_id, subpath=current_subpath))

@mounts_bp.route("/mounts/<int:mount_id>/permissions", methods=["GET", "POST"])
@login_required
def manage_permissions(mount_id):
    print(f"\n=== [PERMISSIONS ROUTE] mount_id={mount_id}, method={request.method} ===")
    print(f"[REQUEST] URL={request.url}")
    if request.method == "POST":
        print(f"[REQUEST] FORM payload: {dict(request.form)}")

    with engine.begin() as conn:
        # Fetch mount
        mount = conn.execute(
            text("SELECT * FROM mounted_storages WHERE id=:id"),
            {"id": mount_id},
        ).mappings().first()
        print(f"[MOUNT LOOKUP] => {mount}")
        if not mount:
            print("[ERROR] Mount not found")
            abort(404)

        # Handle form submissions
        if request.method == "POST":
            # --- Delete flow ---
            delete_id = request.form.get("delete_id")
            if delete_id:
                try:
                    delete_id = int(delete_id)
                    print(f"[DELETE FLOW] Requested delete_id={delete_id}")

                    res = conn.execute(
                        text("DELETE FROM permissions WHERE id=:id"),
                        {"id": delete_id},
                    )
                    print(f"[DELETE SQL] Rowcount={res.rowcount}")

                    if res.rowcount > 0:
                        flash("Permission deleted", "info")
                        print(f"[DELETE SUCCESS] id={delete_id}")
                    else:
                        flash("No matching permission found", "warning")
                        print(f"[DELETE NO MATCH] id={delete_id}")

                except Exception as e:
                    print(f"[DELETE ERROR] {e}")
                    flash("Failed to delete permission", "danger")

                print("[RESPONSE] Redirect back to manage_permissions")
                return redirect(url_for("mounts.manage_permissions", mount_id=mount_id))

            # --- Add/update flow ---
            subject_raw = request.form.get("subject")
            perms_selected = request.form.getlist("perms")
            print(f"[UPSERT FLOW] subject={subject_raw}, perms_selected={perms_selected}")

            if subject_raw and perms_selected:
                subject_type, subject_id = subject_raw.split(":", 1)
                subject_id = int(subject_id)
                perms = sum(int(p) for p in perms_selected)

                print(f"[UPSERT DATA] subject_type={subject_type}, subject_id={subject_id}, perms={perms}")

                res = conn.execute(
                    text("""
                        INSERT INTO permissions (storage_id, subject_type, subject_id, perms, created_at)
                        VALUES (:sid, :stype, :sid2, :perms, CURRENT_TIMESTAMP)
                        ON CONFLICT(storage_id, subject_type, subject_id)
                        DO UPDATE SET perms=:perms, created_at=CURRENT_TIMESTAMP
                    """),
                    {
                        "sid": mount_id,
                        "stype": subject_type,
                        "sid2": subject_id,
                        "perms": perms,
                    },
                )
                print(f"[UPSERT SQL] Rowcount={res.rowcount}")
                flash("Permission saved", "success")

                print("[RESPONSE] Redirect back to manage_permissions")
                return redirect(url_for("mounts.manage_permissions", mount_id=mount_id))
            else:
                print("[UPSERT WARN] No subject or perms provided")

        # --- Fetch data for GET render ---
        users = conn.execute(
            text("SELECT id, username FROM users ORDER BY username")
        ).mappings().all()
        groups = conn.execute(
            text("SELECT id, name FROM groups ORDER BY name")
        ).mappings().all()

        raw_perms = conn.execute(
            text("SELECT * FROM permissions WHERE storage_id=:id"),
            {"id": mount_id},
        ).mappings().all()
        print(f"[PERMS FETCHED] {raw_perms}")

    # Helper: perms → labels
    def perms_to_labels(perms: int) -> str:
        labels = []
        if perms & 1: labels.append("Read")
        if perms & 2: labels.append("Write")
        if perms & 4: labels.append("Delete")
        if perms & 8: labels.append("Admin")
        return ", ".join(labels) if labels else "—"

    perms = [
        {
            "id": p["id"],
            "subject_type": p["subject_type"],
            "subject_id": p["subject_id"],
            "perms": p["perms"],
            "labels": perms_to_labels(p["perms"]),
        }
        for p in raw_perms
    ]

    users_map = {u["id"]: u["username"] for u in users}
    groups_map = {g["id"]: g["name"] for g in groups}

    print(f"[RENDER] mount={mount['name']} | perms_count={len(perms)}")
    print("[RESPONSE] Rendering permissions.html\n")

    return render_template(
        "permissions.html",
        mount=mount,
        users=users,
        groups=groups,
        users_map=users_map,
        groups_map=groups_map,
        perms=perms,
    )

