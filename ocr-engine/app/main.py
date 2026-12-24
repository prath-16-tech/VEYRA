"""VEYRA OCR engine: FastAPI app (port 8001).

Endpoints
- GET  /health             -> {"status": "ok"}
- POST /ocr/extract        multipart file upload           -> OCRResult
- POST /ocr/extract-path   JSON, file on the shared disk   -> OCRResult
- POST /extract            multipart, for the backend's current OCRClient
- GET  /ocr/engine         which engine is configured and whether it loads

OCR failures come back as ``extraction_status: "failed"`` with a short reason.
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, UploadFile, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.extraction.engine import OCREngineError, get_engine
from app.extraction.pipeline import extract, failed_result
from app.schemas.output import BackendExtractResponse, ExtractPathRequest, OCRResult

logger = logging.getLogger("veyra.ocr")
VERSION = "0.1.0"


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    if settings.preload and settings.engine == "paddle":
        try:
            get_engine().load()  # type: ignore[attr-defined]
        except OCREngineError as exc:
            logger.warning("OCR engine preload failed: %s", exc)
    yield


app = FastAPI(
    title="VEYRA OCR Engine",
    version=VERSION,
    description=(
        "Turns prescription and lab-report images/PDFs into structured, reviewable data. "
        "Every extracted item is returned with status 'pending': a person must verify it."
    ),
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


async def _read_upload(file: UploadFile, limit: int) -> bytes:
    """Read at most limit+1 bytes, so an oversized upload is detected without buffering all of it."""
    data = await file.read(limit + 1)
    await file.close()
    return data


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ocr/engine", tags=["health"])
def engine_info() -> dict[str, object]:
    settings = get_settings()
    engine = get_engine()
    info: dict[str, object] = {"engine": settings.engine, "name": engine.name, "version": engine.version}
    loader = getattr(engine, "load", None)
    if loader is not None:
        try:
            loader()
            info["available"] = True
            info["version"] = engine.version
        except OCREngineError as exc:
            info["available"] = False
            info["error"] = str(exc)
    else:
        info["available"] = True
    return info


@app.post("/ocr/extract", response_model=OCRResult, tags=["ocr"])
async def ocr_extract(
    file: UploadFile = File(..., description="JPEG, PNG, WebP or PDF, at most OCR_MAX_UPLOAD_MB"),
    document_type: Optional[str] = Form(
        "other", description="prescription | lab_report | other (other spellings are accepted; unknown = auto-detect)"
    ),
    document_id: Optional[str] = Form(None),
) -> OCRResult:
    settings = get_settings()
    data = await _read_upload(file, settings.max_upload_bytes)
    return extract(data, document_type, document_id)


@app.post(
    "/ocr/extract-path",
    response_model=OCRResult,
    tags=["ocr"],
    responses={400: {"model": OCRResult}, 404: {"model": OCRResult}},
)
def ocr_extract_path(payload: ExtractPathRequest):
    """OCR a file the backend already stored, on a disk both services share.

    ``storage_path`` may be absolute or relative to ``OCR_BASE_DIR``; either way
    it must resolve to a file inside ``OCR_BASE_DIR``.
    """
    settings = get_settings()
    base = Path(settings.base_dir).resolve()
    raw = Path(payload.storage_path)
    try:
        target = (raw if raw.is_absolute() else base / raw).resolve()
    except (OSError, RuntimeError, ValueError):
        target = None
    if target is None or not target.is_relative_to(base):
        result = failed_result("storage_path is outside the OCR base directory", document_id=payload.document_id)
        return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content=result.model_dump(mode="json"))
    if not target.is_file():
        result = failed_result("file not found", document_id=payload.document_id)
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content=result.model_dump(mode="json"))
    if target.stat().st_size > settings.max_upload_bytes:
        return failed_result(f"file is larger than {settings.max_upload_mb} MB", document_id=payload.document_id)
    return extract(target.read_bytes(), payload.document_type, payload.document_id)


@app.post(
    "/extract",
    response_model=BackendExtractResponse,
    tags=["backend compatibility"],
    responses={422: {"model": BackendExtractResponse}},
)
async def backend_extract(
    file: UploadFile = File(...),
    document_type: Optional[str] = Form("other"),
    document_id: Optional[str] = Form(None),
):
    """Same pipeline, shaped for ``backend/app/integrations/ocr_client.py`` as it is on origin/backend.

    That client reads ``raw_text``, ``structured_fields``, ``confidence_score`` and
    ``engine_version``, and calls ``raise_for_status()``. A failed extraction is
    therefore answered with HTTP 422, so the backend records the document as
    ``ocr_failed`` instead of storing an empty "completed" extraction.
    """
    settings = get_settings()
    data = await _read_upload(file, settings.max_upload_bytes)
    result = BackendExtractResponse.from_result(extract(data, document_type, document_id))
    if result.extraction_status == "failed":
        return JSONResponse(status_code=422, content=result.model_dump(mode="json"))
    return result


if __name__ == "__main__":  # python -m app.main  (uses OCR_PORT)
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=get_settings().port)
