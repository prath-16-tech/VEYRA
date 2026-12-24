from typing import Any
import httpx

from app.core.config import get_settings


class MedicalIntelligenceClient:
    """Integration client for Person 04's Medical Intelligence Module."""

    def __init__(self) -> None:
        self.settings = get_settings()

    def analyze_verified_records(
        self, patient_id: str, records: list[dict[str, Any]], allergies: list[dict[str, Any]] | None = None
    ) -> dict[str, Any]:
        """
        Forward patient-verified medical records to Person 04's intelligence service.
        The backend never fabricates diagnoses or clinical recommendations.
        """
        if self.settings.MEDICAL_INTELLIGENCE_USE_MOCK:
            return {
                "status": "mock_adapter",
                "patient_id": patient_id,
                "records_received": len(records),
                "message": "Medical Intelligence service not configured; mock adapter active.",
            }
        if not self.settings.MEDICAL_INTELLIGENCE_URL:
            raise RuntimeError("Medical Intelligence service URL is not configured.")

        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"{self.settings.MEDICAL_INTELLIGENCE_URL.rstrip('/')}/analyze",
                json={"patient_id": patient_id, "records": records, "allergies": allergies or []},
            )
            response.raise_for_status()
            return response.json()

    def analyze(self, patient_id: str, records: list[dict[str, Any]], allergies: list[dict[str, Any]]) -> dict[str, Any]:
        return self.analyze_verified_records(patient_id, records, allergies)
