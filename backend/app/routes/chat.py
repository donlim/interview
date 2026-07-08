"""Chat — ask questions against a workspace's documents (RAG).

Retrieve top chunks -> grounded prompt -> LLM -> persist both turns. Runs on the
stub LLM with no API key; set ANTHROPIC_API_KEY for real answers.
"""
from typing import List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..auth import get_current_user, require_member
from ..db import get_db, new_id, now
from core import retriever
from core.llm import complete

router = APIRouter(prefix="/api/workspaces/{workspace_id}", tags=["chat"])

SYSTEM = (
    "You answer questions using ONLY the provided context from the user's documents. "
    "Cite sources inline as [n] using the bracketed numbers in the context. "
    "If the answer is not in the context, say you couldn't find it in the documents."
)


class ChatRequest(BaseModel):
    question: str
    document_ids: Optional[List[str]] = None  # scope to specific docs; None = whole workspace


def _record(workspace_id: str, user_id: Optional[str], role: str, content: str) -> None:
    with get_db() as conn:
        conn.execute(
            """INSERT INTO messages (id, workspace_id, user_id, role, content, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (new_id(), workspace_id, user_id, role, content, now()),
        )


@router.get("/messages")
def list_messages(workspace_id: str, user: dict = Depends(get_current_user)):
    require_member(workspace_id, user["id"])
    with get_db() as conn:
        rows = conn.execute(
            """SELECT m.id, m.user_id, m.role, m.content, m.created_at, u.name AS sender_name
                 FROM messages m LEFT JOIN users u ON u.id = m.user_id
                WHERE m.workspace_id = ? ORDER BY m.created_at""",
            (workspace_id,),
        ).fetchall()
    return [dict(r) for r in rows]


@router.post("/chat")
def chat(workspace_id: str, body: ChatRequest, user: dict = Depends(get_current_user)):
    require_member(workspace_id, user["id"])
    question = body.question.strip()

    hits = retriever.search(workspace_id, question, body.document_ids, limit=6)

    # Label each hit with its document name so citations reference the right doc.
    names = _doc_names(workspace_id, [h.document_id for h in hits])
    context = "\n\n".join(
        f"[{i + 1}] ({names.get(h.document_id, 'doc')} {h.location or ''}) {h.text}"
        for i, h in enumerate(hits)
    ) or "(no relevant documents found)"

    answer = complete(SYSTEM, f"Context:\n{context}\n\nQuestion: {question}")

    _record(workspace_id, user["id"], "user", question)
    _record(workspace_id, None, "assistant", answer)

    citations = [
        {
            "n": i + 1,
            "document_id": h.document_id,
            "filename": names.get(h.document_id),
            "location": h.location,
        }
        for i, h in enumerate(hits)
    ]
    return {"answer": answer, "citations": citations}


def _doc_names(workspace_id: str, doc_ids: list) -> dict:
    ids = list(dict.fromkeys(doc_ids))  # de-dup, preserve order
    if not ids:
        return {}
    placeholders = ",".join("?" * len(ids))
    with get_db() as conn:
        rows = conn.execute(
            f"SELECT id, filename FROM documents WHERE id IN ({placeholders})", ids
        ).fetchall()
    return {r["id"]: r["filename"] for r in rows}
