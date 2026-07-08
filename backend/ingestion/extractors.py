"""Turn raw file bytes into a list of (location, text) blocks.

`location` is a human-readable citation anchor: "p.3", "slide 5", "Sheet1".
One block per natural unit (PDF page / PPTX slide / XLSX sheet); the chunker
splits blocks further if they're large. Pure functions on bytes — safe to run in
a threadpool.
"""
import io
from typing import List, Tuple

Block = Tuple[str, str]  # (location, text)


def extract(filename: str, data: bytes) -> List[Block]:
    name = filename.lower()
    if name.endswith(".pdf"):
        return _pdf(data)
    if name.endswith(".pptx"):
        return _pptx(data)
    if name.endswith(".xlsx"):
        return _xlsx(data)
    raise ValueError(f"Unsupported file type: {filename}")


def _pdf(data: bytes) -> List[Block]:
    import fitz  # PyMuPDF

    out: List[Block] = []
    doc = fitz.open(stream=data, filetype="pdf")
    try:
        for i, page in enumerate(doc):
            text = page.get_text().strip()
            if text:
                out.append((f"p.{i + 1}", text))
    finally:
        doc.close()
    return out


def _pptx(data: bytes) -> List[Block]:
    from pptx import Presentation

    prs = Presentation(io.BytesIO(data))
    out: List[Block] = []
    for i, slide in enumerate(prs.slides):
        parts: List[str] = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    line = "".join(run.text for run in para.runs)
                    if line.strip():
                        parts.append(line)
            if shape.has_table:
                for row in shape.table.rows:
                    parts.append("\t".join(cell.text for cell in row.cells))
        text = "\n".join(parts).strip()
        if text:
            out.append((f"slide {i + 1}", text))
    return out


def _xlsx(data: bytes) -> List[Block]:
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    out: List[Block] = []
    try:
        for ws in wb.worksheets:
            lines: List[str] = []
            for row in ws.iter_rows(values_only=True):
                cells = [str(c) for c in row if c is not None]
                if cells:
                    lines.append("\t".join(cells))
            text = "\n".join(lines).strip()
            if text:
                out.append((ws.title, text))
    finally:
        wb.close()
    return out
