# services/permissions.py
from sqlalchemy import text
from services.db import engine

# --- Permission bitmask flags ---
PERM_READ   = 1 << 0   # 1
PERM_WRITE  = 1 << 1   # 2
PERM_DELETE = 1 << 2   # 4
PERM_ADMIN  = 1 << 3   # 8


def user_has_perm(user_id: int, storage_id: int, required_perm: int) -> bool:
    """
    Check if a user has the required permission(s) for a given storage.
    Supports both user-based and group-based permissions.
    """
    with engine.begin() as conn:
        # Direct user permissions
        row = conn.execute(
            text("""
                SELECT perms FROM permissions
                WHERE storage_id = :sid AND subject_type = 'user' AND subject_id = :uid
            """),
            {"sid": storage_id, "uid": user_id}
        ).fetchone()

        user_perms = row.perms if row else 0

        # Group permissions
        group_rows = conn.execute(
            text("""
                SELECT p.perms
                FROM permissions p
                JOIN user_groups ug ON ug.group_id = p.subject_id
                WHERE p.storage_id = :sid
                  AND p.subject_type = 'group'
                  AND ug.user_id = :uid
            """),
            {"sid": storage_id, "uid": user_id}
        ).fetchall()

        for gr in group_rows:
            user_perms |= gr.perms

    return (user_perms & required_perm) == required_perm


def grant_perm(subject_type: str, subject_id: int, storage_id: int, perm: int):
    """
    Grant a permission to a user or group for a storage (SQLite-safe).
    """
    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO permissions (storage_id, subject_type, subject_id, perms)
                VALUES (:sid, :stype, :sid2, :perm)
                ON CONFLICT(storage_id, subject_type, subject_id)
                DO UPDATE SET perms = perms | :perm
            """),
            {"sid": storage_id, "stype": subject_type, "sid2": subject_id, "perm": perm}
        )



def revoke_perm(subject_type: str, subject_id: int, storage_id: int, perm: int):
    """
    Revoke a permission from a user or group (SQLite-safe).
    """
    with engine.begin() as conn:
        conn.execute(
            text("""
                UPDATE permissions
                SET perms = perms & ~:perm
                WHERE storage_id = :sid
                  AND subject_type = :stype
                  AND subject_id = :sid2
            """),
            {"sid": storage_id, "stype": subject_type, "sid2": subject_id, "perm": perm}
        )

