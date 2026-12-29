"""Database connection.

The database address comes from the DATABASE_URL environment variable,
so the same code works on your laptop and when deployed.
"""

import os

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.config import IS_PRODUCTION

# Local development falls back to the throwaway database from docker-compose.yml.
# In production there is no fallback: a missing DATABASE_URL stops the app from starting,
# so it can never run with a default password.
_DEV_DATABASE_URL = "postgresql+psycopg://fareway:fareway@localhost:5432/fareway"  # pragma: allowlist secret

DATABASE_URL = os.getenv("DATABASE_URL") or ("" if IS_PRODUCTION else _DEV_DATABASE_URL)
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL must be set in production")

# The engine manages connections to Postgres. pool_pre_ping checks a
# connection is still alive before using it.
engine = create_engine(DATABASE_URL, pool_pre_ping=True)


def database_is_up() -> bool:
    """Return True if we can run a trivial query against the database."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_db():
    """Gives each request its own database session, and always closes it afterwards."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
