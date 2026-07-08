"""Keyword search over extracted chunks, backed by SQLite FTS5.

Plain functions, no abstraction layer — this is a POC. `index_chunk` writes to
the FTS mirror on the caller's connection (same transaction as the chunk insert);
`search` scopes matches to a workspace.
"""
import re
from dataclasses import dataclass
from typing import List, Optional

from app.db import get_db


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    location: Optional[str]
    text: str


def index_chunk(conn, chunk_id: str, document_id: str, workspace_id: str,
                location: Optional[str], text: str) -> None:
    conn.execute(
        """INSERT INTO chunks_fts (chunk_id, document_id, workspace_id, location, text)
           VALUES (?, ?, ?, ?, ?)""",
        (chunk_id, document_id, workspace_id, location, text),
    )


def _fts_query(query: str) -> Optional[str]:
    # OR the word tokens, each quoted, so user input can't inject FTS operators.
    terms = re.findall(r"\w+", query.lower())
    return " OR ".join(f'"{t}"' for t in terms) if terms else None


def search(workspace_id: str, query: str,
           document_ids: Optional[List[str]] = None,
           limit: int = 6) -> List[RetrievedChunk]:
    match = _fts_query(query)
    if not match:
        return []
    sql = ["SELECT chunk_id, document_id, location, text FROM chunks_fts",
           "WHERE chunks_fts MATCH ? AND workspace_id = ?"]
    params: list = [match, workspace_id]
    if document_ids:  # scope chat/search to specific documents
        placeholders = ",".join("?" * len(document_ids))
        sql.append(f"AND document_id IN ({placeholders})")
        params.extend(document_ids)
    sql.append("ORDER BY rank LIMIT ?")
    params.append(limit)
    with get_db() as conn:
        rows = conn.execute(" ".join(sql), params).fetchall()
    return [RetrievedChunk(r["chunk_id"], r["document_id"], r["location"], r["text"]) for r in rows]
