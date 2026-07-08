"""Workspaces + membership CRUD. Every read/write is membership-checked."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..auth import get_current_user, require_member
from ..db import get_db, new_id, now

router = APIRouter(prefix="/api/workspaces", tags=["workspaces"])


class CreateWorkspace(BaseModel):
    name: str


class AddMember(BaseModel):
    user_id: str
    role: str = "member"


@router.get("")
def list_my_workspaces(user: dict = Depends(get_current_user)):
    """Workspaces the caller belongs to."""
    with get_db() as conn:
        rows = conn.execute(
            """SELECT w.id, w.name, w.created_at, m.role
                 FROM workspaces w
                 JOIN memberships m ON m.workspace_id = w.id
                WHERE m.user_id = ?
                ORDER BY w.created_at DESC""",
            (user["id"],),
        ).fetchall()
    return [dict(r) for r in rows]


@router.post("")
def create_workspace(body: CreateWorkspace, user: dict = Depends(get_current_user)):
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Workspace name is required")
    ws_id = new_id()
    with get_db() as conn:
        conn.execute(
            "INSERT INTO workspaces (id, name, created_at) VALUES (?, ?, ?)",
            (ws_id, name, now()),
        )
        conn.execute(
            "INSERT INTO memberships (workspace_id, user_id, role, created_at) VALUES (?, ?, ?, ?)",
            (ws_id, user["id"], "owner", now()),
        )
    return {"id": ws_id, "name": name, "role": "owner"}


@router.get("/{workspace_id}")
def get_workspace(workspace_id: str, user: dict = Depends(get_current_user)):
    require_member(workspace_id, user["id"])
    with get_db() as conn:
        ws = conn.execute("SELECT * FROM workspaces WHERE id = ?", (workspace_id,)).fetchone()
    return dict(ws)


@router.get("/{workspace_id}/members")
def list_members(workspace_id: str, user: dict = Depends(get_current_user)):
    require_member(workspace_id, user["id"])
    with get_db() as conn:
        rows = conn.execute(
            """SELECT u.id, u.name, m.role, m.created_at
                 FROM memberships m
                 JOIN users u ON u.id = m.user_id
                WHERE m.workspace_id = ?
                ORDER BY m.created_at""",
            (workspace_id,),
        ).fetchall()
    return [dict(r) for r in rows]


@router.post("/{workspace_id}/members")
def add_member(workspace_id: str, body: AddMember, user: dict = Depends(get_current_user)):
    require_member(workspace_id, user["id"])
    with get_db() as conn:
        target = conn.execute("SELECT id FROM users WHERE id = ?", (body.user_id,)).fetchone()
        if target is None:
            raise HTTPException(status_code=404, detail="User not found")
        conn.execute(
            """INSERT OR IGNORE INTO memberships (workspace_id, user_id, role, created_at)
               VALUES (?, ?, ?, ?)""",
            (workspace_id, body.user_id, body.role, now()),
        )
    return {"ok": True}
