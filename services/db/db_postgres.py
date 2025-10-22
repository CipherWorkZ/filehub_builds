import os
from sqlalchemy import create_engine
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
load_dotenv(os.path.join(BASE_DIR, ".env"))

DB_URL = os.getenv("DB_URL", "postgresql://user:pass@localhost:5432/storage_db")
engine = create_engine(DB_URL, echo=False, future=True)

def init_db():
    """Init PostgreSQL DB (assumes schema migration tool like Alembic later)."""
    print("📦 Connecting to PostgreSQL...")
    # For now: just check connection
    with engine.begin() as conn:
        conn.exec_driver_sql("SELECT 1")
    print("✅ PostgreSQL database ready.")
