"""OCR for scanned / image-only PDF pages.

OCR is only applied to pages detected as having (almost) no extractable text.
PaddleOCR is used when installed (``pip install paddleocr paddlepaddle``). If it
is not installed, the pages are reported back so the caller can surface a clear
warning (and, when the Claude provider is enabled with consent, the pipeline
sends the original PDF to Claude, which reads scanned pages natively).
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)
_engine = None


def paddle_available() -> bool:
    try:
        import paddleocr  # noqa: F401

        return True
    except Exception:  # noqa: BLE001
        return False


def _get_engine():
    global _engine
    if _engine is None:
        from paddleocr import PaddleOCR

        _engine = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
    return _engine


def ocr_pdf_pages(doc, pages: list[int]) -> tuple[list[tuple[int, str]], str | None]:
    """Return ([(page_no, line_text)], warning)."""
    if not paddle_available():
        return [], (
            f"{len(pages)} page(s) appear to be scanned images (pages {', '.join(map(str, pages[:10]))}). "
            "Local OCR (PaddleOCR) is not installed on this server."
        )
    import numpy as np

    lines: list[tuple[int, str]] = []
    engine = _get_engine()
    for pno in pages:
        pix = doc[pno - 1].get_pixmap(dpi=200)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        result = engine.ocr(img, cls=True) or []
        for page_res in result:
            for entry in page_res or []:
                text = entry[1][0]
                if text and text.strip():
                    lines.append((pno, text.strip()))
    return lines, None
