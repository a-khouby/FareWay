"""Database connection.

The database address comes from the DATABASE_URL environment variable,
so the same code works on your laptop and when deployed.
"""

import os

from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://fareway:fareway@localhost:5432/fareway",
)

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
