"""Medicine safety endpoints: unified check, duplicates, interactions, allergies."""

from fastapi import APIRouter, Depends

from app.api.dependencies import ServiceContainer, get_services
from app.schemas.safety import SafetyCheckRequest, SafetyCheckResponse

router = APIRouter(prefix="/api/v1/safety", tags=["Medicine Safety"])


@router.post("/check", response_model=SafetyCheckResponse)
def run_full_safety_check(
    payload: SafetyCheckRequest,
    services: ServiceContainer = Depends(get_services),
):
    """Run duplicate ingredient, documented interaction, and allergy checks on verified records only."""
    return services.safety_engine.evaluate(payload)


@router.post("/duplicates")
def check_duplicate_ingredients(
    payload: SafetyCheckRequest,
    services: ServiceContainer = Depends(get_services),
):
    report = services.safety_engine.evaluate(payload)
    return {
        "patient_id": report.patient_id,
        "verified_records_evaluated": report.verified_records_evaluated,
        "unverified_records_excluded": report.unverified_records_excluded,
        "duplicate_ingredients": [d.model_dump() for d in report.duplicate_ingredients],
        "unmatched_medicines": [u.model_dump() for u in report.unmatched_medicines],
        "disclaimer": report.disclaimer,
    }


@router.post("/interactions")
def check_drug_interactions(
    payload: SafetyCheckRequest,
    services: ServiceContainer = Depends(get_services),
):
    report = services.safety_engine.evaluate(payload)
    return {
        "patient_id": report.patient_id,
        "verified_records_evaluated": report.verified_records_evaluated,
        "unverified_records_excluded": report.unverified_records_excluded,
        "interactions": [i.model_dump() for i in report.interactions],
        "unknown_interaction_pairs": [p.model_dump() for p in report.unknown_interaction_pairs],
        "coverage_note": report.coverage_note,
        "disclaimer": report.disclaimer,
    }


@router.post("/allergies")
def check_patient_allergies(
    payload: SafetyCheckRequest,
    services: ServiceContainer = Depends(get_services),
):
    report = services.safety_engine.evaluate(payload)
    return {
        "patient_id": report.patient_id,
        "verified_records_evaluated": report.verified_records_evaluated,
        "unverified_records_excluded": report.unverified_records_excluded,
        "allergy_flags": [a.model_dump() for a in report.allergy_flags],
        "uncertain_allergies": [u.model_dump() for u in report.uncertain_allergies],
        "disclaimer": report.disclaimer,
    }
