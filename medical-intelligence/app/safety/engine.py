"""Orchestrates duplicate, interaction, and allergy checks with frontend alert projection."""

from __future__ import annotations

from datetime import datetime, timezone

from app.logging_config import get_logger
from app.medicines.catalogue import MedicineCatalogue
from app.medicines.normaliser import IngredientNormaliser
from app.safety.allergies import AllergyCrossChecker
from app.safety.duplicates import ResolvedMedicationContext, detect_duplicate_ingredients
from app.safety.interactions import InteractionChecker
from app.safety.verification import (
    build_record_reference,
    extract_verified_medications,
    is_record_verified,
)
from app.schemas.records import MedicalRecordInput, PatientAllergyInput
from app.schemas.safety import (
    FrontendSafetyAlert,
    SafetyCheckRequest,
    SafetyCheckResponse,
    UnmatchedMedicineNote,
)

logger = get_logger("safety.engine")


class SafetyEngine:
    """Unified deterministic medicine safety engine over verified patient records only."""

    def __init__(
        self,
        catalogue: MedicineCatalogue,
        normaliser: IngredientNormaliser,
        interaction_checker: InteractionChecker,
        allergy_checker: AllergyCrossChecker,
    ) -> None:
        self.catalogue = catalogue
        self.normaliser = normaliser
        self.interaction_checker = interaction_checker
        self.allergy_checker = allergy_checker

    def evaluate(self, request: SafetyCheckRequest) -> SafetyCheckResponse:
        """Run all safety checks strictly on human-verified records and verified allergies."""
        return self.check_records(
            patient_id=request.patient_id,
            records=request.records,
            allergies=request.allergies,
        )

    def check_records(
        self,
        *,
        patient_id: str,
        records: list[MedicalRecordInput],
        allergies: list[PatientAllergyInput],
    ) -> SafetyCheckResponse:
        now_iso = datetime.now(timezone.utc).isoformat()
        verified_records = [r for r in records if is_record_verified(r)]
        unverified_excluded = len(records) - len(verified_records)

        resolved_meds: list[ResolvedMedicationContext] = []
        unmatched_meds: list[UnmatchedMedicineNote] = []

        for record in verified_records:
            rec_ref = build_record_reference(record)
            for med in extract_verified_medications(record):
                norm = self.normaliser.normalise_medicine(
                    medicine_id=med.medicine_id,
                    medicine_name=med.medicine_name,
                    strength=med.strength,
                    dosage_form=med.dosage_form,
                    is_verified=True,
                )
                display_name = (
                    f"{med.medicine_name} {med.strength}".strip()
                    if med.strength and med.strength.lower() not in med.medicine_name.lower()
                    else med.medicine_name
                )
                if not norm.resolved:
                    unmatched_meds.append(
                        UnmatchedMedicineNote(
                            medicine_name=display_name,
                            record_reference=rec_ref,
                            reason="; ".join(norm.notes) or "Not found in prototype reference catalogue.",
                        )
                    )
                    continue
                resolved_meds.append(
                    ResolvedMedicationContext(
                        display_name=display_name,
                        normalised=norm,
                        record_reference=rec_ref,
                    )
                )

        duplicates = detect_duplicate_ingredients(resolved_meds)
        interactions, unknown_pairs = self.interaction_checker.check(resolved_meds)
        allergy_flags, uncertain_allergies = self.allergy_checker.check(allergies, resolved_meds)

        frontend_alerts = self._build_frontend_alerts(
            duplicates=duplicates,
            interactions=interactions,
            allergy_flags=allergy_flags,
            detected_at=now_iso,
        )

        logger.info(
            "Safety check complete: patient=%s verified_recs=%d excluded=%d dup=%d int=%d allergy=%d unknown=%d",
            patient_id,
            len(verified_records),
            unverified_excluded,
            len(duplicates),
            len(interactions),
            len(allergy_flags),
            len(unknown_pairs),
        )

        return SafetyCheckResponse(
            patient_id=patient_id,
            checked_at=now_iso,
            verified_records_evaluated=len(verified_records),
            unverified_records_excluded=unverified_excluded,
            verified_medicines_evaluated=len(resolved_meds) + len(unmatched_meds),
            duplicate_ingredients=duplicates,
            interactions=interactions,
            unknown_interaction_pairs=unknown_pairs,
            allergy_flags=allergy_flags,
            uncertain_allergies=uncertain_allergies,
            unmatched_medicines=unmatched_meds,
            frontend_alerts=frontend_alerts,
        )

    def _build_frontend_alerts(
        self,
        *,
        duplicates,
        interactions,
        allergy_flags,
        detected_at: str,
    ) -> list[FrontendSafetyAlert]:
        """Project detailed findings into Person 01's exact MedicineSafetyAlert shape."""
        alerts: list[FrontendSafetyAlert] = []
        for flag in allergy_flags:
            alerts.append(
                FrontendSafetyAlert(
                    id=flag.flag_id,
                    severity=flag.severity.value if flag.severity.value in ("HIGH", "MODERATE", "INFO") else "MODERATE",
                    category="Allergy cross-check",
                    title=f"{flag.allergy_substance} Allergy Cross-Check ({flag.matched_ingredient_name})",
                    involvedMedicines=flag.involved_medicines,
                    reason=flag.reason,
                    evidenceSource=flag.source.reference_citation or flag.source.source_name,
                    reviewStatus=flag.review_status,
                    detectedAt=detected_at,
                )
            )
        for dup in duplicates:
            alerts.append(
                FrontendSafetyAlert(
                    id=dup.flag_id,
                    severity=dup.severity.value if dup.severity.value in ("HIGH", "MODERATE", "INFO") else "MODERATE",
                    category="Duplicate active ingredients",
                    title=f"Duplicate Active Ingredient: {dup.ingredient_name}",
                    involvedMedicines=dup.involved_medicines,
                    reason=dup.reason,
                    evidenceSource=dup.source.source_name,
                    reviewStatus=dup.review_status,
                    detectedAt=detected_at,
                )
            )
        for inter in interactions:
            alerts.append(
                FrontendSafetyAlert(
                    id=inter.interaction_id,
                    severity=inter.severity.value if inter.severity.value in ("HIGH", "MODERATE", "INFO") else "INFO",
                    category="Documented drug interactions",
                    title=f"Documented Interaction: {inter.ingredient_a_name} + {inter.ingredient_b_name}",
                    involvedMedicines=inter.involved_medicines,
                    reason=inter.explanation,
                    evidenceSource=inter.source.reference_citation or inter.source.source_name,
                    reviewStatus=inter.review_status,
                    detectedAt=detected_at,
                )
            )
        # Sort HIGH -> MODERATE -> INFO
        order = {"HIGH": 0, "MODERATE": 1, "INFO": 2}
        alerts.sort(key=lambda a: order.get(a.severity, 3))
        return alerts
