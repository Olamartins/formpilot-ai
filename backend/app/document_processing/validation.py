"""Upload validation. Never trusts filename or client-declared MIME type alone:
file contents are inspected (magic bytes + structural checks)."""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PDF_MIME = "application/pdf"
MAX_DOCX_UNCOMPRESSED = 200 * 1024 * 1024  # zip-bomb guard
MAX_ZIP_ENTRIES = 5000
FILENAME_SAFE = re.compile(r"[^A-Za-z0-9 ._\-()]+")


class UploadRejected(Exception):
    def __init__(self, message: str, code: str = "invalid_file"):
        super().__init__(message)
        self.message = message
        self.code = code


@dataclass
class ValidatedFile:
    file_type: str  # docx | pdf
    mime_type: str
    page_count: int | None
    safe_filename: str


def sanitize_filename(name: str) -> str:
    name = name.replace("\\", "/").split("/")[-1]
    name = FILENAME_SAFE.sub("_", name).strip(" .") or "document"
    return name[:200]


def validate_upload(data: bytes, filename: str, max_bytes: int, max_pdf_pages: int) -> ValidatedFile:
    if not data:
        raise UploadRejected("The file is empty.", "empty_file")
    if len(data) > max_bytes:
        raise UploadRejected(
            f"The file is larger than the {max_bytes // (1024 * 1024)} MB limit.", "file_too_large"
        )
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    safe = sanitize_filename(filename)

    if data[:4] == b"PK\x03\x04":
        if ext not in ("docx",):
            raise UploadRejected("Only .docx Word documents and .pdf files are supported.", "unsupported_type")
        _validate_docx(data)
        return ValidatedFile("docx", DOCX_MIME, None, safe)
    if data[:5] == b"%PDF-":
        if ext != "pdf":
            raise UploadRejected("File extension does not match its contents (expected .pdf).", "type_mismatch")
        pages = _validate_pdf(data, max_pdf_pages)
        return ValidatedFile("pdf", PDF_MIME, pages, safe)
    if data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        raise UploadRejected(
            "Legacy .doc files are not supported. Please save the document as .docx and try again.",
            "unsupported_type",
        )
    raise UploadRejected("Only .docx Word documents and .pdf files are supported.", "unsupported_type")


def _validate_docx(data: bytes) -> None:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise UploadRejected("The Word document appears to be corrupted.", "corrupt_file") from e
    infos = zf.infolist()
    if len(infos) > MAX_ZIP_ENTRIES:
        raise UploadRejected("The Word document has an unexpected structure.", "suspicious_file")
    total = 0
    names = set()
    for info in infos:
        total += info.file_size
        names.add(info.filename)
        if info.filename.startswith("/") or ".." in info.filename.split("/"):
            raise UploadRejected("The Word document has an unexpected structure.", "suspicious_file")
    if total > MAX_DOCX_UNCOMPRESSED:
        raise UploadRejected("The Word document is too large once decompressed.", "suspicious_file")
    if "[Content_Types].xml" not in names or "word/document.xml" not in names:
        raise UploadRejected("This file is not a valid .docx Word document.", "invalid_file")
    if any(n.lower().endswith("vbaproject.bin") for n in names):
        raise UploadRejected("Macro-enabled documents are not accepted.", "macro_document")
    try:
        ct = zf.read("[Content_Types].xml").decode("utf-8", "ignore")
    except Exception as e:  # noqa: BLE001
        raise UploadRejected("The Word document appears to be corrupted.", "corrupt_file") from e
    if "macroEnabled" in ct:
        raise UploadRejected("Macro-enabled documents are not accepted.", "macro_document")


def _validate_pdf(data: bytes, max_pages: int) -> int:
    import pymupdf

    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as e:  # noqa: BLE001
        raise UploadRejected("The PDF appears to be corrupted.", "corrupt_file") from e
    try:
        if doc.needs_pass or doc.is_encrypted:
            raise UploadRejected("Password-protected PDFs are not supported.", "encrypted_file")
        pages = doc.page_count
        if pages == 0:
            raise UploadRejected("The PDF has no pages.", "empty_file")
        if pages > max_pages:
            raise UploadRejected(f"The PDF has {pages} pages; the limit is {max_pages}.", "too_many_pages")
    finally:
        doc.close()
    # Active content is never executed by us, but we refuse it as a precaution.
    head = data[: 5 * 1024 * 1024]
    if re.search(rb"/(JavaScript|JS|Launch|EmbeddedFile)\b", head):
        raise UploadRejected("PDFs containing scripts or embedded files are not accepted.", "active_content")
    return pages
