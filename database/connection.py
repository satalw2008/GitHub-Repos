"""
database/connection.py
──────────────────────
Single source for the SQLAlchemy engine and session factory.
All other modules import get_session() from here — nothing else
should create engines or connections directly.
"""

import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session

# Load .env from project root (one level up from this file)
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), '..', '.env'))

DB_HOST     = os.getenv("DB_HOST",     "localhost")
DB_PORT     = os.getenv("DB_PORT",     "5432")
DB_NAME     = os.getenv("DB_NAME",     "kansha_inventory")
DB_USER     = os.getenv("DB_USER",     "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")

DATABASE_URL = (
    f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}"
    f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

# Connection pool settings suitable for a single-user desktop app
engine = create_engine(
    DATABASE_URL,
    pool_size=5,          # keep 5 connections alive
    max_overflow=10,      # allow 10 extra under burst load
    pool_pre_ping=True,   # test connection before using (handles stale connections)
    echo=False,           # set True temporarily to debug SQL queries
)

SessionFactory = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def get_session() -> Session:
    """
    Return a new database session.
    Always use as a context manager:

        with get_session() as session:
            session.query(...)
    """
    return SessionFactory()


def test_connection() -> bool:
    """Quick connectivity check — returns True if database is reachable."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as e:
        print(f"[DB] Connection failed: {e}")
        return False


if __name__ == "__main__":
    if test_connection():
        print("✅  Connected to PostgreSQL successfully.")
    else:
        print("❌  Could not connect. Check your .env credentials.")
