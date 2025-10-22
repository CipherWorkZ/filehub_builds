from sqlalchemy import text
from services.db import engine

def list_groups():
    """Return all groups."""
    with engine.begin() as conn:
        rows = conn.execute(text("""
            SELECT id, name, created_at
            FROM groups
            ORDER BY id ASC
        """)).mappings().all()
    return [dict(r) for r in rows]


def get_group(group_id: int):
    """Fetch group by ID."""
    with engine.begin() as conn:
        row = conn.execute(text("""
            SELECT id, name, created_at
            FROM groups
            WHERE id = :id
        """), {"id": group_id}).mappings().first()
    return dict(row) if row else None


def create_group(name: str):
    """Create a new group."""
    with engine.begin() as conn:
        result = conn.execute(text("""
            INSERT INTO groups (name)
            VALUES (:n)
            RETURNING id
        """), {"n": name})
        gid = result.scalar_one()
    return get_group(gid)


def update_group(group_id: int, **fields):
    """Update group name."""
    if "name" not in fields or not fields["name"]:
        return get_group(group_id)

    with engine.begin() as conn:
        conn.execute(text("""
            UPDATE groups
            SET name = :n
            WHERE id = :id
        """), {"n": fields["name"], "id": group_id})

    return get_group(group_id)


def delete_group(group_id: int):
    """Delete group and relations."""
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM user_groups WHERE group_id = :id"), {"id": group_id})
        result = conn.execute(text("DELETE FROM groups WHERE id = :id"), {"id": group_id})
    return result.rowcount > 0


# --- User membership handling ---
def list_group_users(group_id: int):
    """List all users in a group."""
    with engine.begin() as conn:
        rows = conn.execute(text("""
            SELECT u.id, u.username, u.email, u.is_admin, u.is_active
            FROM users u
            JOIN user_groups ug ON u.id = ug.user_id
            WHERE ug.group_id = :gid
        """), {"gid": group_id}).mappings().all()
    return [dict(r) for r in rows]


def add_user_to_group(user_id: int, group_id: int):
    """Attach user to group."""
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT OR IGNORE INTO user_groups (user_id, group_id)
            VALUES (:uid, :gid)
        """), {"uid": user_id, "gid": group_id})
    return True


def remove_user_from_group(user_id: int, group_id: int):
    """Detach user from group."""
    with engine.begin() as conn:
        conn.execute(text("""
            DELETE FROM user_groups
            WHERE user_id = :uid AND group_id = :gid
        """), {"uid": user_id, "gid": group_id})
    return True
