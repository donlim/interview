"""Split extracted blocks into chunks small enough to retrieve and cite.

Simple char-budget splitting on line boundaries — good enough at MB scale and
keeps each chunk tied to its source location. No token counting, no overlap;
those are easy upgrades later if retrieval quality needs them.
"""
from typing import List, Tuple

MAX_CHARS = 1200

Chunk = Tuple[int, str, str]  # (ordinal, location, text)


def chunk_blocks(blocks: List[Tuple[str, str]]) -> List[Chunk]:
    out: List[Chunk] = []
    ordinal = 0
    for location, text in blocks:
        for piece in _split(text, MAX_CHARS):
            out.append((ordinal, location, piece))
            ordinal += 1
    return out


def _split(text: str, max_chars: int) -> List[str]:
    text = text.strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    chunks: List[str] = []
    cur = ""
    for line in (ln for ln in text.split("\n") if ln.strip()):
        if cur and len(cur) + len(line) + 1 > max_chars:
            chunks.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
        # A single line longer than the budget: hard-split it.
        while len(cur) > max_chars:
            chunks.append(cur[:max_chars])
            cur = cur[max_chars:]
    if cur.strip():
        chunks.append(cur)
    return chunks
