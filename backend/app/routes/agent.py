"""Agent runs — produce a report from a workspace's documents.

Minimal + synchronous: gather the workspace's chunks, ask the LLM for a
structured markdown report, store it. (A real system would run this in the
background for large corpora; out of scope for the POC.)
"""
from fastapi import APIRouter, Depends, HTTPException

from ..auth import get_current_user, require_member
from ..db import get_db, new_id, now
from core.llm import complete

router = APIRouter(prefix="/api/workspaces/{workspace_id}/agent-runs", tags=["agent"])

SYSTEM = (
    "You are an analyst. Produce a concise structured report in markdown that "
    "summarizes the key points, findings, and risks across the provided documents. "
    "Reference document names where relevant."
)
MAX_CONTEXT_CHARS = 12000


@router.get("")
def list_runs(workspace_id: str, user: dict = Depends(get_current_user)):
    require_member(workspace_id, user["id"])
    with get_db() as conn:
        rows = conn.execute(
            """SELECT id, status, report, created_at FROM agent_runs
                WHERE workspace_id = ? ORDER BY created_at DESC LIMIT 10""",
            (workspace_id,),
        ).fetchall()
    return [dict(r) for r in rows]


@router.post("")
def run_agent(workspace_id: str, user: dict = Depends(get_current_user)):
    require_member(workspace_id, user["id"])
    with get_db() as conn:
        chunks = conn.execute(
            """SELECT d.filename, c.location, c.text
                 FROM chunks c JOIN documents d ON d.id = c.document_id
                WHERE c.workspace_id = ? ORDER BY d.created_at, c.ordinal""",
            (workspace_id,),
        ).fetchall()
    if not chunks:
        raise HTTPException(status_code=400, detail="No indexed documents to report on")

    context = "\n".join(
        f"[{r['filename']} {r['location'] or ''}] {r['text']}" for r in chunks
    )[:MAX_CONTEXT_CHARS]
    report = complete(SYSTEM, f"Documents:\n{context}\n\nWrite the report.")

    run_id = new_id()
    with get_db() as conn:
        conn.execute(
            """INSERT INTO agent_runs (id, workspace_id, status, triggered_by, report, created_at, updated_at)
               VALUES (?, ?, 'done', ?, ?, ?, ?)""",
            (run_id, workspace_id, user["id"], report, now(), now()),
        )
    return {"id": run_id, "status": "done", "report": report}
