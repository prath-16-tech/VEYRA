import os
import re
import uuid
from pathlib import Path
from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings

EXTENSION_MAP = {
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/png": ".png",
}


def sanitize_filename(filename: str) -> str:
    """Strip directory components and unsafe characters from a filename."""
    base = os.path.basename(filename or "document")
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:200] or "document"


def validate_upload_file(file: UploadFile, content: bytes) -> tuple[str, str]:
    """Validate MIME type and size, returning (sanitized_original_name, extension)."""
    settings = get_settings()
    content_type = (file.content_type or "").lower()
    if content_type not in settings.allowed_mime_types_list:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{content_type}'. Allowed: {', '.join(settings.allowed_mime_types_list)}",
        )

    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if len(content) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    signatures = {
        "application/pdf": lambda data: b"%PDF-" in data[:1024],
        "image/jpeg": lambda data: data.startswith(b"\xff\xd8\xff"),
        "image/png": lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
    }
    if not signatures[content_type](content):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File content does not match its declared type.")

    ext = EXTENSION_MAP.get(content_type, "")
    return sanitize_filename(file.filename or f"upload{ext}"), ext


def build_safe_storage_path(patient_id: uuid.UUID, stored_filename: str) -> Path:
    """Resolve a safe storage path inside UPLOAD_DIR, preventing path traversal."""
    settings = get_settings()
    base_dir = settings.upload_dir_path.resolve()
    patient_dir = (base_dir / str(patient_id)).resolve()
    if not patient_dir.is_relative_to(base_dir):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid storage path.")
    patient_dir.mkdir(parents=True, exist_ok=True)
    target = (patient_dir / stored_filename).resolve()
    if not target.is_relative_to(patient_dir):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid target file path.")
    return target
