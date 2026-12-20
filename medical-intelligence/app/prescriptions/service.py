"""Prescription history & comparison service over verified prescriptions."""

from __future__ import annotations

from app.medicines.normaliser import IngredientNormaliser, normalise_text
from app.safety.verification import extract_verified_medications, is_record_verified
from app.schemas.prescriptions import (
    PrescriptionCompareRequest,
    PrescriptionCompareResponse,
    PrescriptionMedicineChange,
)
from app.schemas.records import MedicalRecordInput


class PrescriptionComparisonService:
    """Compares two verified prescriptions to highlight additions, removals, and changes."""

    def __init__(self, normaliser: IngredientNormaliser) -> None:
        self.normaliser = normaliser

    def compare(self, request: PrescriptionCompareRequest) -> PrescriptionCompareResponse:
        prev_rec = request.previous_prescription
        curr_rec = request.current_prescription

        if not is_record_verified(prev_rec) or not is_record_verified(curr_rec):
            raise ValueError("Only verified prescriptions may be compared.")

        prev_map = self._index_meds(prev_rec)
        curr_map = self._index_meds(curr_rec)

        all_keys = sorted(set(prev_map.keys()) | set(curr_map.keys()))
        changes: list[PrescriptionMedicineChange] = []
        counts = {"added": 0, "removed": 0, "modified": 0, "unchanged": 0}

        for key in all_keys:
            prev_entry = prev_map.get(key)
            curr_entry = curr_map.get(key)

            if prev_entry is None and curr_entry is not None:
                med, ing_ids = curr_entry
                counts["added"] += 1
                changes.append(
                    PrescriptionMedicineChange(
                        change_type="added",
                        medicine_name=med.medicine_name,
                        ingredient_ids=ing_ids,
                        current_strength=med.strength,
                        current_frequency=med.frequency,
                        current_duration=med.duration,
                        current_record_id=curr_rec.id,
                    )
                )
            elif curr_entry is None and prev_entry is not None:
                med, ing_ids = prev_entry
                counts["removed"] += 1
                changes.append(
                    PrescriptionMedicineChange(
                        change_type="removed",
                        medicine_name=med.medicine_name,
                        ingredient_ids=ing_ids,
                        previous_strength=med.strength,
                        previous_frequency=med.frequency,
                        previous_duration=med.duration,
                        previous_record_id=prev_rec.id,
                    )
                )
            elif prev_entry is not None and curr_entry is not None:
                p_med, p_ings = prev_entry
                c_med, c_ings = curr_entry
                modified = (
                    (p_med.strength or "").strip().lower() != (c_med.strength or "").strip().lower()
                    or (p_med.frequency or "").strip().lower() != (c_med.frequency or "").strip().lower()
                    or (p_med.duration or "").strip().lower() != (c_med.duration or "").strip().lower()
                )
                ctype = "modified" if modified else "unchanged"
                counts[ctype] += 1
                changes.append(
                    PrescriptionMedicineChange(
                        change_type=ctype,
                        medicine_name=c_med.medicine_name,
                        ingredient_ids=c_ings or p_ings,
                        previous_strength=p_med.strength,
                        current_strength=c_med.strength,
                        previous_frequency=p_med.frequency,
                        current_frequency=c_med.frequency,
                        previous_duration=p_med.duration,
                        current_duration=c_med.duration,
                        previous_record_id=prev_rec.id,
                        current_record_id=curr_rec.id,
                    )
                )

        return PrescriptionCompareResponse(
            previous_record_id=prev_rec.id,
            current_record_id=curr_rec.id,
            previous_date=prev_rec.record_date,
            current_date=curr_rec.record_date,
            changes=changes,
            summary=counts,
        )

    def _index_meds(self, record: MedicalRecordInput) -> dict[str, tuple]:
        indexed: dict[str, tuple] = {}
        for med in extract_verified_medications(record):
            norm = self.normaliser.normalise_medicine(
                medicine_id=med.medicine_id,
                medicine_name=med.medicine_name,
                strength=med.strength,
                dosage_form=med.dosage_form,
                is_verified=True,
            )
            ing_ids = sorted(i.ingredient_id for i in norm.active_ingredients)
            key = "|".join(ing_ids) if ing_ids else normalise_text(med.medicine_name)
            indexed[key] = (med, ing_ids)
        return indexed
