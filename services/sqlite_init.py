import os
import pathlib
from sqlalchemy import text
from services.db_sqlite import engine
from schema import seed

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

def init_sqlite_db():
    """Ensure SQLite schema + seed are applied if db is missing."""
    db_path = os.path.join(BASE_DIR, "db", "storage.db")
    pathlib.Path(os.path.join(BASE_DIR, "db")).mkdir(exist_ok=True)

    if not os.path.exists(db_path):
        print("📦 No DB found, creating new SQLite database...")

        # Apply schema
        schema_file = os.path.join(BASE_DIR, "schema", "001_init_sqlite.sql")
        with open(schema_file, "r") as f:
            raw_sql = f.read()

        # Split on semicolons so SQLite doesn’t choke
        statements = [s.strip() for s in raw_sql.split(";") if s.strip()]
        with engine.begin() as conn:
            for stmt in statements:
                conn.exec_driver_sql(stmt)

        # Seed defaults
        seed.seed()
    else:
        print("✅ SQLite DB already exists")
