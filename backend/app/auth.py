"""Stubbed auth: the current user is whoever the `X-User-Id` header names.

Not in scope to do this properly (per the brief). But membership is real — every
workspace route checks that the caller actually belongs to the workspace.
"""
from typing import Optional

from fastapi import Header, HTTPException

from .db import get_db


def get_current_user(x_user_id: Optional[str] = Header(default=None)) -> dict:
    """Resolve the caller from the X-User-Id header, or 401."""
    if not x_user_id:
        raise HTTPException(status_code=401, detail="Missing X-User-Id header")
    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (x_user_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="Unknown or missing user")
    return dict(row)


def require_member(workspace_id: str, user_id: str) -> dict:
    """Ensure user_id is a member of workspace_id; return the membership row or 403/404."""
    with get_db() as conn:
        ws = conn.execute("SELECT id FROM workspaces WHERE id = ?", (workspace_id,)).fetchone()
        if ws is None:
            raise HTTPException(status_code=404, detail="Workspace not found")
        member = conn.execute(
            "SELECT * FROM memberships WHERE workspace_id = ? AND user_id = ?",
            (workspace_id, user_id),
        ).fetchone()
    if member is None:
        raise HTTPException(status_code=403, detail="Not a member of this workspace")
    return dict(member)
