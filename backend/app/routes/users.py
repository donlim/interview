"""Users — read-only list for the frontend's user-switcher (stubbed auth)."""
from fastapi import APIRouter

from ..db import get_db

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("")
def list_users():
    with get_db() as conn:
        rows = conn.execute("SELECT id, name FROM users ORDER BY name").fetchall()
    return [dict(r) for r in rows]
