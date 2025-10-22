import os
import pathlib
from sqlalchemy import create_engine
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
load_dotenv(os.path.join(BASE_DIR, ".env"))

DB_FILE = os.path.join(BASE_DIR, "db", "storage.db")
DB_URL = os.getenv("DB_URL", f"sqlite:///{DB_FILE}")

engine = create_engine(DB_URL, echo=False, future=True)

def init_db():
    """Init SQLite DB schema + seed if not exists"""
    pathlib.Path(os.path.join(BASE_DIR, "db")).mkdir(exist_ok=True)

    if not os.path.exists(DB_FILE):
        print("📦 No SQLite DB found, creating new one...")
        schema_file = os.path.join(BASE_DIR, "schema", "001_init_sqlite.sql")
        with open(schema_file, "r") as f:
            sql_script = f.read()

        with engine.begin() as conn:
            for stmt in sql_script.split(";"):
                stmt = stmt.strip()
                if stmt:
                    conn.exec_driver_sql(stmt)

        from schema import seed
        seed.seed()
    else:
        print("✅ SQLite database already exists.")
