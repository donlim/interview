"""Documents — upload + synchronous ingestion (extract -> chunk -> index).

POC scale: files are small, so we extract inline and return the final status.
No background queue, no separate storage — we index from the uploaded bytes and
keep the extracted chunks (the original file isn't retained).
"""
import asyncio

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from ..auth import get_current_user, require_member
from ..db import get_db, new_id, now
from core import retriever
from ingestion.chunker import chunk_blocks
from ingestion.extractors import extract

router = APIRouter(prefix="/api/workspaces/{workspace_id}/documents", tags=["documents"])

ALLOWED_EXTS = {".pdf", ".pptx", ".xlsx"}


def _ext(filename: str) -> str:
    return "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


@router.get("")
def list_documents(workspace_id: str, user: dict = Depends(get_current_user)):
    require_member(workspace_id, user["id"])
    with get_db() as conn:
        rows = conn.execute(
            """SELECT d.id, d.filename, d.status, d.error, d.created_at,
                      u.name AS uploaded_by_name
                 FROM documents d LEFT JOIN users u ON u.id = d.uploaded_by
                WHERE d.workspace_id = ? ORDER BY d.created_at DESC""",
            (workspace_id,),
        ).fetchall()
    return [dict(r) for r in rows]


@router.get("/{document_id}/content")
def get_document_content(
    workspace_id: str, document_id: str, user: dict = Depends(get_current_user)
):
    """Full extracted text of a document, chunk by chunk in order — for the viewer."""
    require_member(workspace_id, user["id"])
    with get_db() as conn:
        doc = conn.execute(
            "SELECT id, filename FROM documents WHERE id = ? AND workspace_id = ?",
            (document_id, workspace_id),
        ).fetchone()
        if doc is None:
            raise HTTPException(status_code=404, detail="Document not found")
        rows = conn.execute(
            "SELECT ordinal, location, text FROM chunks WHERE document_id = ? ORDER BY ordinal",
            (document_id,),
        ).fetchall()
    return {"id": doc["id"], "filename": doc["filename"], "chunks": [dict(r) for r in rows]}


@router.post("")
async def upload_document(
    workspace_id: str,
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
):
    require_member(workspace_id, user["id"])
    filename = file.filename or "upload"
    ext = _ext(filename)
    if ext not in ALLOWED_EXTS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext or '?'}'. Allowed: pdf, pptx, xlsx",
        )

    data = await file.read()
    doc_id = new_id()
    with get_db() as conn:
        conn.execute(
            """INSERT INTO documents (id, workspace_id, filename, content_type, status, uploaded_by, created_at)
               VALUES (?, ?, ?, ?, 'extracting', ?, ?)""",
            (doc_id, workspace_id, filename, file.content_type or ext, user["id"], now()),
        )

    try:
        # Parsing is blocking/CPU-bound — keep it off the event loop.
        blocks = await asyncio.to_thread(extract, filename, data)
        chunks = chunk_blocks(blocks)
        with get_db() as conn:
            for ordinal, location, text in chunks:
                cid = new_id()
                conn.execute(
                    """INSERT INTO chunks (id, document_id, workspace_id, ordinal, location, text)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (cid, doc_id, workspace_id, ordinal, location, text),
                )
                retriever.index_chunk(conn, cid, doc_id, workspace_id, location, text)
            conn.execute("UPDATE documents SET status = 'indexed' WHERE id = ?", (doc_id,))
        return {"id": doc_id, "filename": filename, "status": "indexed"}
    except Exception as exc:
        with get_db() as conn:
            conn.execute(
                "UPDATE documents SET status = 'failed', error = ? WHERE id = ?",
                (str(exc), doc_id),
            )
        return {"id": doc_id, "filename": filename, "status": "failed", "error": str(exc)}
