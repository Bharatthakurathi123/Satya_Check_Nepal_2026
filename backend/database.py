"""SQLAlchemy engine, session factory, and FastAPI session dependency.

The database is configured through ``DATABASE_URL`` (see config.py / .env). It is
intended to point at a Postgres or MySQL server; the ORM models are
database-agnostic so switching engines only changes the URL and driver.
"""

from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

import config


engine = create_engine(
    config.DATABASE_URL,
    pool_pre_ping=True,  # transparently recover from dropped connections
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    pass


# Columns added after the initial schema shipped. ``create_all`` only creates
# missing tables, never missing columns, so we add these in place on startup.
# Kept intentionally small — reach for a real migration tool if this grows.
_ADDED_COLUMNS: dict[str, dict[str, str]] = {
    "feedback": {
        "status": "VARCHAR(20) NOT NULL DEFAULT 'new'",
        "admin_reply": "TEXT",
        "replied_at": "TIMESTAMP",
        "replied_by_id": "INTEGER",
    },
}


def _apply_column_migrations() -> None:
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    with engine.begin() as conn:
        for table, columns in _ADDED_COLUMNS.items():
            if table not in existing_tables:
                continue  # create_all already built it with every column
            present = {c["name"] for c in inspector.get_columns(table)}
            for name, ddl in columns.items():
                if name not in present:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))


def init_db() -> None:
    """Create tables that don't exist yet. Called once on app startup."""
    import models  # noqa: F401  (ensures models are registered on Base)

    Base.metadata.create_all(bind=engine)
    _apply_column_migrations()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a request-scoped session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
