"""Search — keyword lookup over a workspace's indexed chunks.

Returns hits with their document filename so the UI can group matches by
document ("this term appears in sample.pdf here, and in resume.pdf here").
"""
from fastapi import APIRouter, Depends

from ..auth import get_current_user, require_member
from ..db import get_db
from core import retriever

router = APIRouter(prefix="/api/workspaces/{workspace_id}", tags=["search"])


@router.get("/search")
def search(workspace_id: str, q: str, user: dict = Depends(get_current_user)):
    require_member(workspace_id, user["id"])
    hits = retriever.search(workspace_id, q, limit=30)

    ids = list({h.document_id for h in hits})
    names = {}
    if ids:
        placeholders = ",".join("?" * len(ids))
        with get_db() as conn:
            for r in conn.execute(
                f"SELECT id, filename FROM documents WHERE id IN ({placeholders})", ids
            ).fetchall():
                names[r["id"]] = r["filename"]

    return [
        {
            "chunk_id": h.chunk_id,
            "document_id": h.document_id,
            "filename": names.get(h.document_id),
            "location": h.location,
            "text": h.text,
        }
        for h in hits
    ]
