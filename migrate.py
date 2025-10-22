#!/usr/bin/env python3
import sqlite3
from pathlib import Path
from dotenv import dotenv_values

# Paths
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "db" / "storage.db"
ENV_PATH = BASE_DIR / ".env"

def main():
    if not DB_PATH.exists():
        print(f"❌ DB not found at {DB_PATH}")
        return
    if not ENV_PATH.exists():
        print(f"❌ .env not found at {ENV_PATH}")
        return

    # Load env file
    env_data = dotenv_values(str(ENV_PATH))
    env_keys = {k.lower().replace("_", ".") for k in env_data.keys() if k}

    # Connect to SQLite
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # Fetch keys from DB
    cur.execute("SELECT key FROM settings")
    db_keys = {row[0] for row in cur.fetchall()}

    # Compare
    missing_in_db = env_keys - db_keys
    missing_in_env = db_keys - env_keys

    print("🔎 Settings consistency check")
    print(f"📂 Loaded {len(env_keys)} keys from .env")
    print(f"🗄️  Found {len(db_keys)} keys in DB")

    if missing_in_db:
        print("\n⚠️ Present in .env but missing in DB:")
        for key in sorted(missing_in_db):
            print(f"  - {key}")

    if missing_in_env:
        print("\n⚠️ Present in DB but missing in .env:")
        for key in sorted(missing_in_env):
            print(f"  - {key}")

    if not missing_in_db and not missing_in_env:
        print("\n✅ All keys match between .env and DB!")

    conn.close()

if __name__ == "__main__":
    main()
