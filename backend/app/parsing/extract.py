"""Text and table extraction from PDF and DOCX files, with page geometry kept for PDFs.

Lifted from the previous layout-audit engines; everything resume-specific was dropped.
"""
from __future__ import annotations

import importlib.util
import io
from dataclasses import dataclass, field

import docx
import pymupdf as fitz
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

from ..errors import AppError

_HAS_NUMPY = importlib.util.find_spec("numpy") is not None  # PyMuPDF's find_tables needs it; the deployed bundle leaves it out
_W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MIN_TEXT_CHARS = 20


@dataclass
class Line:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    page: int = 0

    @property
    def yc(self) -> float:
        return (self.y0 + self.y1) / 2


@dataclass
class Extracted:
    kind: str                                   # "pdf" | "docx"
    text: str                                   # reading-order text, one line per visual row
    lines: list[Line] = field(default_factory=list)   # PDF only; empty for DOCX
    tables: list[list[list[str]]] = field(default_factory=list)
    page_count: int = 1


def detect_type(filename: str, data: bytes) -> str:
    """'pdf' | 'docx' | 'csv' | 'xlsx', or AppError."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext == "pdf" and data[:1024].find(b"%PDF-") != -1:
        return "pdf"
    if ext in ("docx", "xlsx") and data[:4] in (b"PK\x03\x04", b"\xd0\xcf\x11\xe0"):
        if data[:4] == b"\xd0\xcf\x11\xe0":
            raise AppError("UNSUPPORTED_TYPE", f"This looks like a legacy .{ext[:3]} or password-protected file. Save it as .{ext} without a password.")
        return ext
    if ext == "csv":
        return "csv"
    if ext == "xls":
        raise AppError("UNSUPPORTED_TYPE", "Legacy .xls files are not supported. Save the sheet as .xlsx.")
    if ext in ("pdf", "docx", "xlsx"):
        raise AppError("CORRUPT_FILE", f"The file has a .{ext} extension but its contents are not a valid {ext.upper()}.")
    raise AppError("UNSUPPORTED_TYPE", "Upload a .csv, .xlsx, .pdf or .docx file.")


# ------------------------------------------------------------------ PDF

def _open_pdf(data: bytes) -> fitz.Document:
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:  # PyMuPDF raises several unrelated types
        raise AppError("CORRUPT_FILE", "This PDF could not be opened. It may be damaged.") from exc
    if doc.needs_pass:
        doc.close()
        raise AppError("ENCRYPTED_PDF", "This PDF is password-protected. Remove the password and upload again.")
    if doc.page_count == 0:
        doc.close()
        raise AppError("CORRUPT_FILE", "This PDF has no pages.")
    return doc


def _page_lines(page: fitz.Page, pno: int) -> list[Line]:
    lines: list[Line] = []
    for block in page.get_text("dict").get("blocks", []):
        if block.get("type") != 0:
            continue
        for ln in block.get("lines", []):
            spans = [s for s in ln.get("spans", []) if s.get("text", "").strip()]
            if not spans:
                continue
            text = "".join(s["text"] for s in ln["spans"]).strip()
            x0, y0, x1, y1 = ln["bbox"]
            lines.append(Line(text=text, x0=x0, y0=y0, x1=x1, y1=y1, page=pno))
    return lines


def rows_of(lines: list[Line]) -> list[list[Line]]:
    """Group lines whose vertical centres are within a few points into visual rows, left to right."""
    rows: list[list[Line]] = []
    for ln in sorted(lines, key=lambda l: (l.page, l.yc, l.x0)):
        tol = max(2.0, (ln.y1 - ln.y0) * 0.4)
        if rows and rows[-1][0].page == ln.page and abs(rows[-1][0].yc - ln.yc) <= tol:
            rows[-1].append(ln)
        else:
            rows.append([ln])
    return [sorted(row, key=lambda l: l.x0) for row in rows]


def _ruled_tables(lines: list[Line], drawings: list[dict]) -> list[list[list[str]]]:
    """Table cells from drawn rules, without numpy: vertical strokes give the column edges, text rows inside
    the drawn area give the rows. Good enough for the ruled totals block of a typical invoice."""
    xs: set[float] = set()
    ys: list[tuple[float, float]] = []
    for d in drawings:
        r = d.get("rect")
        if r is None:
            continue
        if r.width < 1.5 and r.height > 4:          # vertical line
            xs.add(round(r.x0))
        elif r.width > 4 and r.height > 4:          # rectangle (a cell or a row box)
            xs.update((round(r.x0), round(r.x1)))
            ys.append((r.y0, r.y1))
    if len(xs) < 3 or not ys:
        return []
    cols = sorted(xs)
    top, bottom = min(y0 for y0, _ in ys), max(y1 for _, y1 in ys)
    inside = [l for l in lines if l.yc >= top - 2 and l.yc <= bottom + 2 and l.x0 >= cols[0] - 2 and l.x1 <= cols[-1] + 2]
    rows: list[list[str]] = []
    for row in rows_of(inside):
        cells = [""] * (len(cols) - 1)
        for l in row:
            for c in range(len(cols) - 1):
                if cols[c] - 2 <= l.x0 < cols[c + 1]:
                    cells[c] = (cells[c] + " " + l.text).strip()
                    break
        if any(cells):
            rows.append(cells)
    return [rows] if len(rows) >= 2 else []


def _page_tables(page: fitz.Page, lines: list[Line]) -> list[list[list[str]]]:
    drawings = page.get_drawings()
    strokes = sum(len(d.get("items", [])) for d in drawings)
    if strokes < 6:  # a ruled table needs several drawn strokes; skip plain pages quickly
        return []
    if not _HAS_NUMPY:
        return _ruled_tables(lines, drawings)
    try:
        out = []
        for tbl in page.find_tables().tables:
            rows = [[("" if c is None else str(c)).strip() for c in row] for row in tbl.extract()]
            if tbl.row_count >= 2 and tbl.col_count >= 2 and sum(1 for r in rows for c in r if c) >= 3:
                out.append(rows)
        if out:
            return out
    except Exception:
        pass  # best effort; fall through to the geometric reading
    return _ruled_tables(lines, drawings)


def extract_pdf(data: bytes) -> Extracted:
    doc = _open_pdf(data)
    try:
        lines: list[Line] = []
        tables: list[list[list[str]]] = []
        for pno, page in enumerate(doc, start=1):
            page_lines = _page_lines(page, pno)
            lines += page_lines
            tables += _page_tables(page, page_lines)
        text = "\n".join(" ".join(l.text for l in row) for row in rows_of(lines))
        page_count = doc.page_count
    finally:
        doc.close()
    if len(text.strip()) < MIN_TEXT_CHARS:
        raise AppError("SCANNED_DOCUMENT", "This PDF has no selectable text (it is probably a scan). Type the invoice details in manually.")
    return Extracted(kind="pdf", text=text, lines=lines, tables=tables, page_count=page_count)


# ------------------------------------------------------------------ DOCX

def _open_docx(data: bytes):
    try:
        return docx.Document(io.BytesIO(data))
    except Exception as exc:
        raise AppError("CORRUPT_FILE", "This Word document could not be opened. It may be damaged.") from exc


def _table_rows(tbl: Table) -> list[list[str]]:
    rows = []
    for row in tbl.rows:
        seen: set[int] = set()
        cells = []
        for cell in row.cells:
            if id(cell._tc) in seen:  # merged cells repeat
                continue
            seen.add(id(cell._tc))
            cells.append(" ".join(p.text.strip() for p in cell.paragraphs if p.text.strip()))
        if any(cells):
            rows.append(cells)
    return rows


def extract_docx(data: bytes) -> Extracted:
    document = _open_docx(data)
    out: list[str] = []
    tables: list[list[list[str]]] = []
    for child in document.element.body.iterchildren():
        if child.tag == qn("w:p"):
            text = Paragraph(child, document).text.strip()
            if text:
                out.append(text)
        elif child.tag == qn("w:tbl"):
            rows = _table_rows(Table(child, document))
            tables.append(rows)
            out += ["\t".join(c for c in r if c) for r in rows]
    for box in document.element.body.iter(f"{{{_W_NS}}}txbxContent"):
        for p in box.iter(f"{{{_W_NS}}}p"):
            t = "".join(x.text or "" for x in p.iter(f"{{{_W_NS}}}t")).strip()
            if t and t not in out:
                out.append(t)
    text = "\n".join(out)
    if len(text.strip()) < MIN_TEXT_CHARS:
        raise AppError("SCANNED_DOCUMENT", "This document has almost no text. Type the invoice details in manually.")
    return Extracted(kind="docx", text=text, tables=tables)


def extract(filename: str, data: bytes) -> Extracted:
    kind = detect_type(filename, data)
    if kind == "pdf":
        return extract_pdf(data)
    if kind == "docx":
        return extract_docx(data)
    raise AppError("UNSUPPORTED_TYPE", "Invoice documents must be .pdf or .docx.")
