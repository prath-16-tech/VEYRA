from dataclasses import dataclass
from typing import Any, Optional
import httpx

from app.core.config import get_settings


@dataclass
class OCRResult:
    raw_text: str
    structured_fields: dict[str, Any]
    confidence_score: Optional[float]
    engine_version: str


class OCRClient:
    """Integration client for Person 03's OCR Engine."""

    def __init__(self) -> None:
        self.settings = get_settings()

    def extract_document(self, file_path: str, mime_type: str, document_type: str) -> OCRResult:
        """
        Send a document to the external OCR service or use the documented mock adapter
        when OCR_USE_MOCK=true or OCR_SERVICE_URL is not configured.
        """
        if self.settings.OCR_USE_MOCK:
            return OCRResult(
                raw_text=f"[MOCK OCR] Extracted text for {document_type} ({mime_type}).",
                structured_fields={
                    "document_type": document_type,
                    "note": "Mock OCR output. Replace with Person 03 OCR service in production.",
                    "observations": [],
                },
                confidence_score=0.0,
                engine_version="mock-adapter-v1",
            )
        if not self.settings.OCR_SERVICE_URL:
            raise RuntimeError("OCR service URL is not configured.")

        with open(file_path, "rb") as f:
            files = {"file": (file_path, f, mime_type)}
            data = {"document_type": document_type}
            with httpx.Client(timeout=30.0) as client:
                response = client.post(
                    f"{self.settings.OCR_SERVICE_URL.rstrip('/')}/extract",
                    files=files,
                    data=data,
                )
                response.raise_for_status()
                payload = response.json()

        return OCRResult(
            raw_text=payload.get("raw_text", ""),
            structured_fields=payload.get("structured_fields", {}),
            confidence_score=payload.get("confidence_score"),
            engine_version=payload.get("engine_version", "person03-ocr"),
        )
