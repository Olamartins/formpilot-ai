"""Document parsing: DOCX (python-docx) and PDF (PyMuPDF) into an ordered list
of structural blocks. Ordering and relationships (tables, list numbering,
headings) are preserved so the interpretation layer can reason about them."""
from __future__ import annotations

import io
import logging
import re
import statistics
from dataclasses import asdict, dataclass, field

from app.document_processing import ocr

log = logging.getLogger(__name__)

CHECKBOX_CHARS = "☐☑☒□■▢◯○●◻◼❏❑"


@dataclass
class Block:
    kind: str  # title | heading | paragraph | list_item | table
    text: str
    index: int
    level: int = 0
    page: int | None = None
    numbered: bool = False
    bold: bool = False
    rows: list[list[str]] = field(default_factory=list)  # for tables

    def to_dict(self) -> dict:
        d = asdict(self)
        if not self.rows:
            d.pop("rows")
        return d


@dataclass
class ParsedDocument:
    file_type: str
    blocks: list[Block]
    page_count: int | None = None
    used_ocr: bool = False
    ocr_pages: list[int] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    title: str | None = None

    def as_text(self) -> str:
        """Linearised text with structural markers, for the LLM prompt."""
        out = []
        for b in self.blocks:
            prefix = f"[p{b.page}] " if b.page else ""
            if b.kind in ("title", "heading"):
                out.append(f"{prefix}{'#' * max(1, b.level or 1)} {b.text}")
            elif b.kind == "list_item":
                out.append(f"{prefix}{'  ' * b.level}- {b.text}")
            elif b.kind == "table":
                out.append(f"{prefix}[TABLE]")
                for r in b.rows:
                    out.append("| " + " | ".join(c.replace("\n", " ") for c in r) + " |")
                out.append("[/TABLE]")
            else:
                out.append(f"{prefix}{b.text}")
        return "\n".join(out)


def clean(text: str) -> str:
    text = text.replace(" ", " ").replace("\t", " ")
    text = re.sub(r"[ ]{2,}", " ", text)
    return text.strip()


def parse_document(data: bytes, file_type: str, min_chars_per_page: int = 40) -> ParsedDocument:
    if file_type == "docx":
        return parse_docx(data)
    if file_type == "pdf":
        return parse_pdf(data, min_chars_per_page)
    raise ValueError(f"Unsupported file type {file_type}")


# --------------------------------------------------------------------- DOCX
def parse_docx(data: bytes) -> ParsedDocument:
    import docx
    from docx.oxml.ns import qn
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    d = docx.Document(io.BytesIO(data))
    blocks: list[Block] = []
    title = (d.core_properties.title or "").strip() or None
    idx = 0
    body = d.element.body
    for child in body.iterchildren():
        if child.tag == qn("w:p"):
            p = Paragraph(child, d)
            text = clean(p.text)
            if not text:
                continue
            style = (p.style.name if p.style is not None else "") or ""
            numbered = child.find(".//" + qn("w:numPr")) is not None or style.lower().startswith("list")
            level = 0
            ilvl = child.find(".//" + qn("w:ilvl"))
            if ilvl is not None:
                try:
                    level = int(ilvl.get(qn("w:val")))
                except (TypeError, ValueError):
                    level = 0
            bold = bool(p.runs) and all((r.bold or (r.style is not None and r.style.font.bold)) for r in p.runs if r.text.strip())
            sl = style.lower()
            if sl == "title":
                kind, lvl = "title", 1
                title = title or text
            elif sl.startswith("heading"):
                kind = "heading"
                m = re.search(r"(\d+)", sl)
                lvl = int(m.group(1)) if m else 1
            elif numbered:
                kind, lvl = "list_item", level
            else:
                kind, lvl = "paragraph", 0
            blocks.append(Block(kind=kind, text=text, index=idx, level=lvl, numbered=numbered, bold=bold))
            idx += 1
        elif child.tag == qn("w:tbl"):
            t = Table(child, d)
            rows: list[list[str]] = []
            for r in t.rows:
                cells = []
                prev = None
                for c in r.cells:
                    # merged cells repeat the same object; keep one copy
                    if prev is not None and c._tc is prev:
                        continue
                    prev = c._tc
                    cells.append(clean(c.text))
                if any(cells):
                    rows.append(cells)
            if rows:
                blocks.append(Block(kind="table", text="", index=idx, rows=rows))
                idx += 1
    if not title:
        for b in blocks:
            if b.kind in ("heading", "title") or (b.bold and len(b.text) < 150):
                title = b.text
                break
    return ParsedDocument(file_type="docx", blocks=blocks, title=title)


# ---------------------------------------------------------------------- PDF
def parse_pdf(data: bytes, min_chars_per_page: int = 40) -> ParsedDocument:
    import pymupdf

    doc = pymupdf.open(stream=data, filetype="pdf")
    parsed = ParsedDocument(file_type="pdf", blocks=[], page_count=doc.page_count)
    try:
        raw_lines: list[tuple[int, str, float, bool]] = []
        sizes: list[float] = []
        scanned_pages: list[int] = []
        for pno in range(doc.page_count):
            page = doc[pno]
            pd = page.get_text("dict", sort=True)
            page_chars = 0
            for b in pd.get("blocks", []):
                if b.get("type") != 0:
                    continue
                for line in b.get("lines", []):
                    spans = [s for s in line.get("spans", []) if s.get("text", "").strip()]
                    if not spans:
                        continue
                    text = clean("".join(s["text"] for s in line["spans"]))
                    if not text:
                        continue
                    size = max(s.get("size", 0) for s in spans)
                    bold = all(("bold" in s.get("font", "").lower()) or (s.get("flags", 0) & 16) for s in spans)
                    raw_lines.append((pno + 1, text, size, bold))
                    sizes.append(size)
                    page_chars += len(text)
            if page_chars < min_chars_per_page:
                scanned_pages.append(pno + 1)

        if scanned_pages:
            parsed.ocr_pages = scanned_pages
            ocr_lines, ocr_warn = ocr.ocr_pdf_pages(doc, scanned_pages)
            if ocr_warn:
                parsed.warnings.append(ocr_warn)
            if ocr_lines:
                parsed.used_ocr = True
                for pno, text in ocr_lines:
                    raw_lines.append((pno, clean(text), 0.0, False))
                raw_lines.sort(key=lambda x: x[0])  # stable: keeps in-page order
    finally:
        doc.close()

    body = statistics.median(sizes) if sizes else 0
    blocks: list[Block] = []
    idx = 0
    for pno, text, size, bold in _merge_wrapped(raw_lines):
        is_heading = body and size >= body * 1.25 and len(text) < 160
        if is_heading:
            level = 1 if size >= body * 1.6 else 2
            kind = "title" if not blocks and level == 1 else "heading"
            blocks.append(Block(kind=kind, text=text, index=idx, level=level, page=pno, bold=bold))
        elif re.match(r"^\s*([\-•●▪◦○☐□]|\(?[a-zA-Z]\)|\(?[ivx]+\)|\d+[.)])\s+", text):
            blocks.append(Block(kind="list_item", text=text, index=idx, page=pno, numbered=True, bold=bold))
        else:
            blocks.append(Block(kind="paragraph", text=text, index=idx, page=pno, bold=bold))
        idx += 1
    parsed.blocks = blocks
    for b in blocks:
        if b.kind in ("title", "heading"):
            parsed.title = b.text
            break
    return parsed


_STARTS_ITEM = re.compile(r"^\s*([\-•●▪◦○☐□]|\(?[a-zA-Z]\)|\(?[ivxIVX]+[.)]|\d+[.)]|Q\d+|Section\b|Part\b)")


def _merge_wrapped(lines: list[tuple[int, str, float, bool]]):
    """Join visually wrapped lines that belong to the same sentence."""
    out: list[list] = []
    for pno, text, size, bold in lines:
        if out:
            prev = out[-1]
            same_style = prev[0] == pno and abs(prev[2] - size) < 0.6 and prev[3] == bold
            continues = (
                same_style
                and not _STARTS_ITEM.match(text)
                and not prev[1].rstrip().endswith(("?", ":", "."))
                and text[:1].islower()
            )
            if continues:
                prev[1] = f"{prev[1]} {text}"
                continue
        out.append([pno, text, size, bold])
    return [tuple(x) for x in out]
