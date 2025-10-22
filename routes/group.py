from flask import Blueprint, request, jsonify, render_template
from services import group as group_service
from services.auth import admin_required

group_bp = Blueprint("group", __name__)

# --- HTML Page ---
@group_bp.route("/groups", methods=["GET"])
@admin_required
def groups_page():
    return render_template("groups.html")

# --- API ---
@group_bp.route("/api/groups", methods=["GET"])
@admin_required
def list_groups():
    return jsonify(group_service.list_groups())

@group_bp.route("/api/groups/<int:group_id>", methods=["GET"])
@admin_required
def get_group(group_id):
    g = group_service.get_group(group_id)
    if not g:
        return jsonify({"error": "Group not found"}), 404
    return jsonify(g)

@group_bp.route("/api/groups", methods=["POST"])
@admin_required
def create_group():
    data = request.json or {}
    name = data.get("name")
    if not name:
        return jsonify({"error": "name required"}), 400
    g = group_service.create_group(name)
    return jsonify(g), 201

@group_bp.route("/api/groups/<int:group_id>", methods=["PUT", "PATCH"])
@admin_required
def update_group(group_id):
    data = request.json or {}
    g = group_service.update_group(group_id, **data)
    if not g:
        return jsonify({"error": "Group not found"}), 404
    return jsonify(g)

@group_bp.route("/api/groups/<int:group_id>", methods=["DELETE"])
@admin_required
def delete_group(group_id):
    ok = group_service.delete_group(group_id)
    if not ok:
        return jsonify({"error": "Group not found"}), 404
    return jsonify({"status": "deleted"})


# --- User membership management ---
@group_bp.route("/api/groups/<int:group_id>/users", methods=["GET"])
@admin_required
def list_group_users(group_id):
    return jsonify(group_service.list_group_users(group_id))

@group_bp.route("/api/groups/<int:group_id>/users/<int:user_id>", methods=["POST"])
@admin_required
def add_user_to_group(group_id, user_id):
    group_service.add_user_to_group(user_id, group_id)
    return jsonify({"status": "added"})

@group_bp.route("/api/groups/<int:group_id>/users/<int:user_id>", methods=["DELETE"])
@admin_required
def remove_user_from_group(group_id, user_id):
    group_service.remove_user_from_group(user_id, group_id)
    return jsonify({"status": "removed"})
