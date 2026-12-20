"""Timeline, summary, prescription comparison, and Person 02 POST /analyze endpoints."""

import json
from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import ServiceContainer, get_services
from app.config import get_settings
from app.schemas.analyze import AnalyzeRequest, AnalyzeResponse
from app.schemas.prescriptions import PrescriptionCompareRequest, PrescriptionCompareResponse
from app.schemas.records import MedicalRecordInput, PatientAllergyInput
from app.schemas.summary import HealthSummaryRequest, HealthSummaryResponse
from app.schemas.timeline import TimelineBuildRequest, TimelineResponse

router = APIRouter(tags=["Timeline, Summary & Integration"])


@router.post("/api/v1/timeline", response_model=TimelineResponse)
def build_timeline_endpoint(
    payload: TimelineBuildRequest,
    services: ServiceContainer = Depends(get_services),
):
    """Organise verified prescriptions, lab reports, and consultations chronologically."""
    return services.timeline_service.build_from_request(payload)


@router.post("/api/v1/summary", response_model=HealthSummaryResponse)
def generate_summary_endpoint(
    payload: HealthSummaryRequest,
    services: ServiceContainer = Depends(get_services),
):
    """Generate deterministic, source-linked English and Hindi summaries from verified records only."""
    return services.summary_service.generate_from_request(payload)


@router.post("/api/v1/prescriptions/compare", response_model=PrescriptionCompareResponse)
def compare_prescriptions_endpoint(
    payload: PrescriptionCompareRequest,
    services: ServiceContainer = Depends(get_services),
):
    """Compare two verified prescriptions to highlight added, removed, and modified medicines."""
    try:
        return services.prescription_service.compare(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze_verified_records(
    payload: AnalyzeRequest,
    services: ServiceContainer = Depends(get_services),
):
    """
    Exact integration contract called by Person 02's `MedicalIntelligenceClient`:
    `POST {MEDICAL_INTELLIGENCE_URL}/analyze`
    """
    safety = services.safety_engine.check_records(
        patient_id=payload.patient_id,
        records=payload.records,
        allergies=payload.allergies,
    )
    timeline = services.timeline_service.build_timeline(
        patient_id=payload.patient_id,
        records=payload.records,
    )
    summary = services.summary_service.generate_summary(
        patient_id=payload.patient_id,
        patient_name=payload.patient_name or "Patient",
        records=payload.records,
    )
    return AnalyzeResponse(
        status="completed",
        patient_id=payload.patient_id,
        records_received=len(payload.records),
        verified_records_evaluated=safety.verified_records_evaluated,
        unverified_records_excluded=safety.unverified_records_excluded,
        safety=safety,
        timeline=timeline,
        summary=summary,
    )


@router.get("/api/v1/demo/patient", response_model=AnalyzeResponse)
def run_synthetic_demo_patient(services: ServiceContainer = Depends(get_services)):
    """Run full end-to-end intelligence pipeline on the synthetic demo patient dataset."""
    demo_path = get_settings().data_path / "demo_patient_records.json"
    if not demo_path.exists():
        raise HTTPException(status_code=404, detail="Synthetic demo dataset not found.")
    with demo_path.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    records = [MedicalRecordInput(**r) for r in raw.get("records", [])]
    allergies = [PatientAllergyInput(**a) for a in raw.get("allergies", [])]
    patient = raw.get("patient", {})
    return analyze_verified_records(
        AnalyzeRequest(
            patient_id=patient.get("patient_id", "demo-patient-001"),
            patient_name=patient.get("full_name", "Aarav Kulkarni"),
            records=records,
            allergies=allergies,
        ),
        services=services,
    )
