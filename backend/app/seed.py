"""Seed a few users so the frontend user-switcher has something to pick.

Idempotent: only inserts if the users table is empty.
"""
from .db import get_db, new_id, now

SEED_USERS = ["Ada", "Grace", "Alan"]


def seed() -> None:
    with get_db() as conn:
        count = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
        if count:
            return
        for name in SEED_USERS:
            conn.execute(
                "INSERT INTO users (id, name, created_at) VALUES (?, ?, ?)",
                (new_id(), name, now()),
            )
