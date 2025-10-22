# routes/user.py
from flask import Blueprint, request, jsonify, render_template
from services import user as user_service
from services.auth import admin_required

user_bp = Blueprint("user", __name__)

# --- HTML page ---
@user_bp.route("/users", methods=["GET"])
@admin_required
def users_page():
    return render_template("users.html")

# --- API endpoints ---
@user_bp.route("/api/users", methods=["GET"])
@admin_required
def list_users():
    return jsonify(user_service.list_users())

@user_bp.route("/api/users/<int:user_id>", methods=["GET"])
@admin_required
def get_user(user_id):
    user = user_service.get_user(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify(user)

@user_bp.route("/api/users", methods=["POST"])
@admin_required
def create_user():
    data = request.json or {}
    username = data.get("username")
    email = data.get("email")
    password = data.get("password")
    is_admin = bool(data.get("is_admin", False))

    if not all([username, email, password]):
        return jsonify({"error": "username, email and password are required"}), 400

    user = user_service.create_user(username, email, password, is_admin)
    return jsonify(user), 201

@user_bp.route("/api/users/<int:user_id>", methods=["PUT", "PATCH"])
@admin_required
def update_user(user_id):
    data = request.json or {}
    user = user_service.update_user(user_id, **data)
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify(user)

@user_bp.route("/api/users/<int:user_id>", methods=["DELETE"])
@admin_required
def delete_user(user_id):
    ok = user_service.delete_user(user_id)
    if not ok:
        return jsonify({"error": "User not found"}), 404
    return jsonify({"status": "deleted"})
