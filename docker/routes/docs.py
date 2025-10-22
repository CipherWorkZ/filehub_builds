import os
from functools import wraps
from flask import Blueprint, session, redirect, url_for, send_from_directory, abort

# Blueprint for docs
docs_bp = Blueprint("docs", __name__, url_prefix="/docs")

# Path to built MkDocs site (after running `mkdocs build`)
DOCS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "site"))


# --- Decorator to require login ---
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return wrapper


# --- Serve docs (all files, subfolders, assets) ---
@docs_bp.route("/", defaults={"path": ""})
@docs_bp.route("/<path:path>")
@login_required
def serve_docs(path):
    # If no path is given → serve main index
    if path == "":
        path = "index.html"

    # If the path points to a folder (e.g. getting-started/)
    full_path = os.path.join(DOCS_DIR, path)
    if os.path.isdir(full_path):
        path = os.path.join(path, "index.html")

    try:
        return send_from_directory(DOCS_DIR, path)
    except FileNotFoundError:
        abort(404)
