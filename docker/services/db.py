import os

DB_BACKEND = os.getenv("DB_BACKEND", "sqlite")  # default to sqlite

if DB_BACKEND == "sqlite":
    from services.db_sqlite import engine, init_db
elif DB_BACKEND == "postgres":
    from services.db_postgres import engine, init_db
else:
    raise ValueError(f"Unsupported DB_BACKEND: {DB_BACKEND}")
