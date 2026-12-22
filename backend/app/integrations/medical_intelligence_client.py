from typing import Any
import httpx

from app.core.config import get_settings


class MedicalIntelligenceClient:
    """Integration client for Person 04's Medical Intelligence Module."""

    def __init__(self) -> None:
        self.settings = get_settings()

    def analyze_verified_records(self, patient_id: str, records: list[dict[str, Any]]) -> dict[str, Any]:
        """
        Forward patient-verified medical records to Person 04's intelligence service.
        The backend never fabricates diagnoses or clinical recommendations.
        """
        if self.settings.MEDICAL_INTELLIGENCE_USE_MOCK or not self.settings.MEDICAL_INTELLIGENCE_URL:
            return {
                "status": "mock_adapter",
                "patient_id": patient_id,
                "records_received": len(records),
                "message": "Medical Intelligence service not configured; mock adapter active.",
            }

        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"{self.settings.MEDICAL_INTELLIGENCE_URL.rstrip('/')}/analyze",
                json={"patient_id": patient_id, "records": records},
            )
            response.raise_for_status()
            return response.json()
