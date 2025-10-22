import os
from sqlalchemy import text
from services.db import engine


def get_dir_size(path: str) -> int:
    """
    Recursively calculate the total size of a directory in bytes.
    Safe against broken symlinks and permission errors.
    """
    total = 0
    for root, _, files in os.walk(path, topdown=True, followlinks=False):
        for f in files:
            try:
                fp = os.path.join(root, f)
                if os.path.islink(fp):
                    continue
                total += os.path.getsize(fp)
            except (OSError, FileNotFoundError):
                continue
    return total


def scan_mount(mount_id: int) -> dict | None:
    """
    Scan a single mount by id, returning stats.
    """
    with engine.begin() as conn:
        row = conn.execute(
            text("SELECT id, name, host_path FROM mounted_storages WHERE id=:id"),
            {"id": mount_id}
        ).mappings().first()

    if not row:
        return None

    # convert RowMapping → plain dict
    mount = dict(row)

    host_path = mount["host_path"]
    if not os.path.exists(host_path):
        return {
            "id": mount["id"],
            "name": mount["name"],
            "host_path": host_path,
            "error": "Path not found",
        }

    statvfs = os.statvfs(host_path)
    total_size = statvfs.f_frsize * statvfs.f_blocks
    free_size = statvfs.f_frsize * statvfs.f_bavail
    used_size = get_dir_size(host_path)

    return {
        "id": mount["id"],
        "name": mount["name"],
        "host_path": host_path,
        "total_size": total_size,
        "used_size": used_size,
        "free_size": free_size,
    }

def scan_all_mounts() -> list[dict]:
    """
    Scan all mount points in the DB.
    """
    with engine.begin() as conn:
        rows = conn.execute(
            text("SELECT id FROM mounted_storages ORDER BY id")
        ).mappings().all()

    results = []
    for row in rows:
        mount_id = row["id"]   # ✅ extract scalar value, not RowMapping
        result = scan_mount(mount_id)
        if result:
            results.append(result)
    return results

