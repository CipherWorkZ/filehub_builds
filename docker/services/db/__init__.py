import os
from urllib.parse import urlparse

DB_URL = os.getenv("DB_URL", "sqlite:///db/storage.db")

if DB_URL.startswith("sqlite:"):
    from .db_sqlite import init_db, engine
elif DB_URL.startswith("postgres:") or DB_URL.startswith("postgresql:"):
    from .db_postgres import init_db, engine
else:
    raise RuntimeError(f"❌ Unsupported DB backend in DB_URL: {DB_URL}")
