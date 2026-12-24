"""The extraction pipeline: bytes in, ``OCRResult`` out. Never raises, never hangs.

1. Sniff the file type from its bytes (PDF, JPEG, PNG, WebP).
2. PDF pages: use the text layer when present, otherwise render at ~200 DPI.
3. Images: preprocess (orientation, resize, denoise, CLAHE, deskew) and OCR,
   retrying other orientations when the first pass reads poorly.
4. Map boxes back to the input image, number them, group into rows.
5. Classify (caller's type first, keywords second) and parse.
6. Score confidence and collect flags. Everything stays "pending".
"""
from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from app.config import Settings, get_settings
from app.confidence import document_confidence
from app.extraction.engine import OCREngine, OCREngineError, TextLine, get_engine
from app.extraction.pdf import PdfError, read_pdf
from app.parsers import classify, group_rows, parse_lab_report, parse_prescription
from app.preprocessing import ImageDecodeError, load_image, orient, orientation_candidates, prepare
from app.schemas.output import BoundingBox, OCRResult, PageDetail, StructuredData

logger = logging.getLogger(__name__)


class ExtractionError(Exception):
    def __init__(self, reason: str, flags: Optional[list[str]] = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.flags = flags or []


@dataclass
class PageResult:
    lines: list[TextLine]
    detail: PageDetail
    flags: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------
# File type
# --------------------------------------------------------------------------


def sniff_type(data: bytes) -> Optional[str]:
    """'pdf', 'image' or None, from magic bytes (the client's content-type is not trusted)."""
    if data[:1024].lstrip().startswith(b"%PDF-") or b"%PDF-" in data[:1024]:
        return "pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n") or data.startswith(b"\xff\xd8\xff"):
        return "image"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image"
    return None


# --------------------------------------------------------------------------
# OCR of one image
# --------------------------------------------------------------------------


def _quality(lines: list[TextLine]) -> tuple[float, float]:
    if not lines:
        return 0.0, 0.0
    chars = sum(len(ln.text) for ln in lines)
    mean_conf = sum(ln.confidence * len(ln.text) for ln in lines) / max(1, chars)
    return mean_conf * chars, mean_conf


def ocr_image(
    image: np.ndarray,
    page: int,
    engine: OCREngine,
    settings: Settings,
    preferred_rotation: Optional[int] = None,
    deadline: Optional[float] = None,
) -> PageResult:
    prepared = prepare(image, settings.resize_min_long_side, settings.resize_max_long_side)
    candidates = orientation_candidates(prepared.gray)
    if preferred_rotation is not None and preferred_rotation in candidates:
        candidates.remove(preferred_rotation)
        candidates.insert(0, preferred_rotation)
    if not settings.orientation_retry:
        candidates = candidates[:1]

    best = None
    last_run = 0.0
    for i, rotation in enumerate(candidates):
        if best is not None:
            if deadline is not None and time.monotonic() + 1.2 * last_run > deadline:
                break  # another pass would not finish in time
            if i >= 2 and best[3] >= 0.5:
                break  # the two likely orientations were readable; skip the unlikely ones
        started = time.monotonic()
        pre = orient(prepared, rotation)
        raw = engine.run(pre.image)
        last_run = time.monotonic() - started
        score, mean_conf = _quality(raw)
        if best is None or score > best[2]:
            best = (pre, raw, score, mean_conf)
        if raw and mean_conf >= settings.orientation_good_confidence and sum(len(r.text) for r in raw) >= 10:
            break
    assert best is not None
    pre, raw, _, mean_conf = best

    lines = [
        TextLine(
            text=ln.text,
            confidence=round(ln.confidence, 4),
            box=[[float(x), float(y)] for x, y in ln.box],
            page=page,
            orig_box=pre.to_original(ln.box),
        )
        for ln in raw
        if ln.text.strip()
    ]
    flags: list[str] = []
    if pre.blurred:
        flags.append(f"page {page} looks blurred; check every field against the original")
    if lines and mean_conf < settings.uncertain_below:
        flags.append(f"page {page} was hard to read (mean OCR confidence {mean_conf:.2f})")
    w, h = pre.original_size
    detail = PageDetail(page=page, source="ocr", width=w, height=h, rotation_applied=pre.rotation, preprocessing=pre.steps)
    return PageResult(lines, detail, flags)


# --------------------------------------------------------------------------
# Whole document
# --------------------------------------------------------------------------


def _collect_pages(
    data: bytes, engine: OCREngine, settings: Settings, deadline: Optional[float] = None
) -> tuple[list[TextLine], list[PageDetail], list[str], set[str]]:
    kind = sniff_type(data)
    if kind is None:
        raise ExtractionError("unsupported file type; send a PDF, JPEG, PNG or WebP file")

    lines: list[TextLine] = []
    details: list[PageDetail] = []
    flags: list[str] = []
    engines: set[str] = set()
    engine_error: Optional[str] = None

    def run_ocr(image: np.ndarray, page: int, preferred: Optional[int]) -> Optional[PageResult]:
        nonlocal engine_error
        try:
            result = ocr_image(image, page, engine, settings, preferred, deadline)
        except OCREngineError as exc:
            engine_error = str(exc)
            flags.append(f"page {page} could not be OCR'd: {exc}")
            return None
        engines.add(f"{engine.name}-{engine.version}")
        return result

    if kind == "pdf":
        try:
            pages, total = read_pdf(data, settings.pdf_dpi, settings.pdf_max_pages, settings.pdf_min_text_chars)
        except PdfError as exc:
            raise ExtractionError(str(exc)) from exc
        if total > len(pages):
            flags.append(f"only the first {len(pages)} of {total} pages were read")
        rotation: Optional[int] = None
        for page in pages:
            if page.text_lines is not None:
                lines.extend(page.text_lines)
                details.append(PageDetail(page=page.number, source="text_layer", width=page.width, height=page.height))
                engines.add("pdf-text-layer")
                continue
            assert page.image is not None
            result = run_ocr(page.image, page.number, rotation)
            if result is not None:
                rotation = result.detail.rotation_applied
                lines.extend(result.lines)
                details.append(result.detail)
                flags.extend(result.flags)
    else:
        try:
            image = load_image(data)
        except ImageDecodeError as exc:
            raise ExtractionError("file is not a readable image", [str(exc)[:200]]) from exc
        result = run_ocr(image, 1, None)
        if result is not None:
            lines.extend(result.lines)
            details.append(result.detail)
            flags.extend(result.flags)

    if not lines:
        if engine_error:
            raise ExtractionError(engine_error, flags)
        raise ExtractionError("no text found in the document", flags)
    return lines, details, flags, engines


def extract_sync(
    data: bytes,
    document_type: Optional[str] = None,
    document_id: Optional[str] = None,
    engine: Optional[OCREngine] = None,
    settings: Optional[Settings] = None,
) -> OCRResult:
    """Run the pipeline in the calling thread. Raises ExtractionError on known failures."""
    settings = settings or get_settings()
    engine = engine or get_engine()
    deadline = time.monotonic() + 0.9 * settings.timeout_seconds
    lines, details, quality_flags, engines = _collect_pages(data, engine, settings, deadline)

    # Stable reading-order ids, unique across pages.
    lines.sort(key=lambda ln: (ln.page, ln.y_center, ln.x_min))
    for i, ln in enumerate(lines, start=1):
        ln.id = i

    rows = group_rows(lines)
    pages_text: dict[int, list[str]] = {}
    for r in rows:
        pages_text.setdefault(r.page, []).append(r.text)
    extracted_text = "\n\n".join("\n".join(t) for _, t in sorted(pages_text.items()))

    doc_type, type_source = classify(document_type, extracted_text)
    threshold = settings.uncertain_below
    structured = StructuredData(document_type=doc_type, document_type_source=type_source, pages=len(details), page_details=details)
    confidences: list[float] = []
    flags: list[str] = []
    if doc_type == "prescription":
        rx = parse_prescription(lines, threshold, document_id)
        structured.prescriber, structured.clinic, structured.document_date = rx.prescriber, rx.clinic, rx.document_date
        structured.patient_details = rx.patient_details
        structured.medications = rx.medications
        flags, confidences = rx.flags, rx.field_confidences
    elif doc_type == "lab_report":
        lab = parse_lab_report(lines, threshold)
        structured.lab_name, structured.document_date, structured.labs = lab.lab_name, lab.document_date, lab.labs
        flags, confidences = lab.flags, lab.field_confidences
    else:
        flags = ["not recognised as a prescription or lab report; no fields were parsed"]
    structured.flags = list(dict.fromkeys(flags + quality_flags))

    return OCRResult(
        extracted_text=extracted_text,
        structured_data=structured.model_dump(mode="json"),
        confidence_score=document_confidence(confidences),
        bounding_boxes=[
            BoundingBox(id=ln.id, page=ln.page, text=ln.text, confidence=round(ln.confidence, 4), box=ln.output_box)
            for ln in lines
        ],
        extraction_status="completed",
        document_id=document_id,
        engine="+".join(sorted(engines)),
    )


def failed_result(reason: str, flags: Optional[list[str]] = None, document_id: Optional[str] = None, engine: Optional[str] = None) -> OCRResult:
    return OCRResult(
        extracted_text=None,
        structured_data={"error": reason, "flags": list(flags or [])},
        confidence_score=None,
        bounding_boxes=None,
        extraction_status="failed",
        document_id=document_id,
        engine=engine,
    )


_executor_lock = threading.Lock()
_executor: Optional[ThreadPoolExecutor] = None


def _get_executor(workers: int) -> ThreadPoolExecutor:
    global _executor
    with _executor_lock:
        if _executor is None:
            _executor = ThreadPoolExecutor(max_workers=max(1, workers), thread_name_prefix="ocr")
        return _executor


def extract(
    data: bytes,
    document_type: Optional[str] = None,
    document_id: Optional[str] = None,
    engine: Optional[OCREngine] = None,
    settings: Optional[Settings] = None,
) -> OCRResult:
    """Run the pipeline with size and time limits. Always returns an OCRResult."""
    settings = settings or get_settings()
    started = time.perf_counter()

    def done(result: OCRResult) -> OCRResult:
        result.processing_ms = int((time.perf_counter() - started) * 1000)
        return result

    if not data:
        return done(failed_result("file is empty", document_id=document_id))
    if len(data) > settings.max_upload_bytes:
        return done(failed_result(f"file is larger than {settings.max_upload_mb} MB", document_id=document_id))

    try:
        engine = engine or get_engine()
    except Exception as exc:  # misconfiguration must not crash the caller either
        return done(failed_result(f"OCR engine unavailable: {exc}", document_id=document_id))
    engine_label = getattr(engine, "name", None)

    future = _get_executor(settings.workers).submit(extract_sync, data, document_type, document_id, engine, settings)
    try:
        return done(future.result(timeout=settings.timeout_seconds))
    except FutureTimeout:
        future.cancel()
        logger.warning("OCR timed out after %.0f s (document_id=%s)", settings.timeout_seconds, document_id)
        return done(failed_result(f"OCR timed out after {settings.timeout_seconds:.0f} s", document_id=document_id, engine=engine_label))
    except ExtractionError as exc:
        return done(failed_result(exc.reason, exc.flags, document_id=document_id, engine=engine_label))
    except Exception as exc:
        logger.exception("Unexpected OCR failure (document_id=%s)", document_id)
        return done(failed_result("internal OCR error", [type(exc).__name__], document_id=document_id, engine=engine_label))
