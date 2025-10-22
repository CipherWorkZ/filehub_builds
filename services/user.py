# services/user.py
from sqlalchemy import text
from services.db import engine
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

ph = PasswordHasher()

def list_users():
    """Return all users for admin listing."""
    with engine.begin() as conn:
        rows = conn.execute(text("""
            SELECT id, username, email, is_admin, is_active, created_at, updated_at
            FROM users
            ORDER BY id ASC
        """)).mappings().all()
    return [dict(r) for r in rows]


def get_user(user_id: int):
    """Fetch single user by ID."""
    with engine.begin() as conn:
        row = conn.execute(text("""
            SELECT id, username, email, is_admin, is_active, created_at, updated_at
            FROM users WHERE id = :id
        """), {"id": user_id}).mappings().first()
    return dict(row) if row else None


def create_user(username: str, email: str, password: str, is_admin: bool = False):
    """Create a new user with local provider."""
    password_hash = ph.hash(password)
    with engine.begin() as conn:
        result = conn.execute(text("""
            INSERT INTO users (username, email, is_admin, is_active)
            VALUES (:u, :e, :a, 1)
            RETURNING id
        """), {"u": username, "e": email, "a": 1 if is_admin else 0})
        user_id = result.scalar_one()

        conn.execute(text("""
            INSERT INTO identities (user_id, provider, password_hash)
            VALUES (:uid, 'local', :ph)
        """), {"uid": user_id, "ph": password_hash})
    return get_user(user_id)


def update_user(user_id: int, **fields):
    """Update username, email, is_admin, is_active, or password."""
    allowed = {"username", "email", "is_admin", "is_active", "password"}
    updates = {k: v for k, v in fields.items() if k in allowed and v is not None}

    if not updates:
        return get_user(user_id)

    with engine.begin() as conn:
        if "password" in updates:
            phash = ph.hash(updates.pop("password"))
            conn.execute(text("""
                UPDATE identities
                SET password_hash = :ph
                WHERE user_id = :uid AND provider = 'local'
            """), {"uid": user_id, "ph": phash})

        if updates:
            set_clause = ", ".join([f"{k} = :{k}" for k in updates.keys()])
            params = updates | {"id": user_id}
            conn.execute(text(f"UPDATE users SET {set_clause}, updated_at = CURRENT_TIMESTAMP WHERE id = :id"), params)

    return get_user(user_id)


def delete_user(user_id: int):
    """Remove user + identities."""
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM identities WHERE user_id = :id"), {"id": user_id})
        conn.execute(text("DELETE FROM users WHERE id = :id"), {"id": user_id})
    return True
