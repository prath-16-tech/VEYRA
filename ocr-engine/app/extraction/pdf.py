"""PDF reading with PyMuPDF: text layer when present, rendered image otherwise."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import cv2
import numpy as np

try:
    import pymupdf as fitz
except ImportError:  # older PyMuPDF releases only ship the legacy name
    import fitz  # type: ignore[no-redef]

from app.extraction.engine import TextLine, rect_box

MAX_RENDER_PIXELS = 40_000_000


class PdfError(ValueError):
    """The bytes are not a readable PDF (corrupt, encrypted, empty)."""


@dataclass
class PdfPage:
    number: int  # 1-based
    width: int  # pixels at the render DPI
    height: int
    text_lines: Optional[list[TextLine]] = None  # set when the text layer is used
    image: Optional[np.ndarray] = None  # BGR render, set when the page needs OCR
    notes: list[str] = field(default_factory=list)


def read_pdf(data: bytes, dpi: int = 200, max_pages: int = 10, min_text_chars: int = 20) -> tuple[list[PdfPage], int]:
    """Return (pages, total_page_count). Only the first ``max_pages`` pages are read."""
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise PdfError(f"cannot open PDF: {exc}") from exc
    try:
        if doc.needs_pass:
            raise PdfError("PDF is password-protected")
        total = doc.page_count
        if total == 0:
            raise PdfError("PDF has no pages")
        pages = [_read_page(doc[i], i + 1, dpi, min_text_chars) for i in range(min(total, max_pages))]
        return pages, total
    except PdfError:
        raise
    except Exception as exc:
        raise PdfError(f"cannot read PDF: {exc}") from exc
    finally:
        doc.close()


def _read_page(page: "fitz.Page", number: int, dpi: int, min_text_chars: int) -> PdfPage:
    rect = page.rect  # displayed (rotated) page size, in points
    if rect.width * rect.height * (dpi / 72) ** 2 > MAX_RENDER_PIXELS:
        dpi = int(72 * (MAX_RENDER_PIXELS / (rect.width * rect.height)) ** 0.5)
    scale = dpi / 72
    width, height = int(round(rect.width * scale)), int(round(rect.height * scale))

    text = page.get_text("text") or ""
    if len("".join(text.split())) >= min_text_chars:
        lines = _text_layer_lines(page, number, scale)
        if lines:
            return PdfPage(number=number, width=width, height=height, text_lines=lines)

    pix = page.get_pixmap(dpi=dpi, alpha=False)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    if pix.n == 1:
        image = cv2.cvtColor(arr, cv2.COLOR_GRAY2BGR)
    else:
        image = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2BGR)
    return PdfPage(number=number, width=pix.width, height=pix.height, image=image)


def _text_layer_lines(page: "fitz.Page", number: int, scale: float) -> list[TextLine]:
    rotate = page.rotation_matrix if page.rotation else None
    lines: list[TextLine] = []
    for block in page.get_text("dict").get("blocks", []):
        for line in block.get("lines", []):
            text = "".join(span.get("text", "") for span in line.get("spans", [])).strip()
            if not text:
                continue
            r = fitz.Rect(line["bbox"])
            if rotate is not None:
                r = r * rotate
            box = rect_box(r.x0 * scale, r.y0 * scale, r.x1 * scale, r.y1 * scale)
            lines.append(TextLine(text=" ".join(text.split()), confidence=1.0, box=_round(box), page=number))
    return lines


def _round(box: list[list[float]]) -> list[list[float]]:
    return [[round(x, 1), round(y, 1)] for x, y in box]
