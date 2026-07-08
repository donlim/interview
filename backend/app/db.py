"""Thin SQLite helpers — no ORM.

Connections are opened per-use (cheap for a local file) so we never share a
connection across threads. FastAPI runs sync route handlers in a threadpool, so
each gets its own short-lived connection.
"""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from uuid import uuid4

from .config import DB_PATH, SCHEMA_PATH


def new_id() -> str:
    return str(uuid4())


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def get_db():
    """Yield a connection; commit on success, rollback on error, always close."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create tables from schema.sql (idempotent)."""
    schema = SCHEMA_PATH.read_text()
    with get_db() as conn:
        conn.executescript(schema)
