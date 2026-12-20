"""Repository helpers for seeding reference datasets and persisting safety alerts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import (
    DataSourceRecord,
    DrugInteractionRecord,
    IngredientRecord,
    MedicineRecord,
    SafetyAlertRecord,
)
from app.logging_config import get_logger
from app.schemas.safety import SafetyCheckResponse

logger = get_logger("db.repository")


class MedicalIntelligenceRepository:
    """SQLAlchemy 2.0 persistence adapter for Person 04 reference tables and safety alerts."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def seed_reference_data(
        self,
        data_dir: Optional[Path] = None,
        source_metadata_path: Optional[Path] = None,
    ) -> dict[str, int]:
        """Idempotently seed sources, ingredients, medicines, and interactions into DB."""
        settings = get_settings()
        base_dir = Path(data_dir) if data_dir else settings.data_path
        src_path = Path(source_metadata_path) if source_metadata_path else settings.source_metadata_file

        counts = {"sources": 0, "ingredients": 0, "medicines": 0, "interactions": 0}

        # 1. Sources
        with src_path.open("r", encoding="utf-8") as f:
            src_data = json.load(f)
        for src in src_data.get("sources", []):
            self.db.merge(
                DataSourceRecord(
                    source_id=src["source_id"],
                    name=src["name"],
                    publisher=src.get("publisher"),
                    version=src.get("version"),
                    retrieval_date=src.get("retrieval_date"),
                    url=src.get("url"),
                    licence_status=src.get("licence_status"),
                    limitations=src.get("limitations"),
                )
            )
            counts["sources"] += 1
        self.db.flush()

        # 2. Ingredients
        with (base_dir / "ingredients.json").open("r", encoding="utf-8") as f:
            ing_data = json.load(f)
        for ing in ing_data.get("ingredients", []):
            self.db.merge(
                IngredientRecord(
                    ingredient_id=ing["ingredient_id"],
                    canonical_name=ing["canonical_name"],
                    international_synonyms=ing.get("international_synonyms", []),
                    atc_code=ing.get("atc_code"),
                    pharmacological_class=ing.get("pharmacological_class"),
                    drug_classes=ing.get("drug_classes", []),
                    source_id=ing["source_id"],
                )
            )
            counts["ingredients"] += 1
        self.db.flush()

        # 3. Medicines
        with (base_dir / "medicine_catalogue.json").open("r", encoding="utf-8") as f:
            med_data = json.load(f)
        for med in med_data.get("medicines", []):
            self.db.merge(
                MedicineRecord(
                    medicine_id=med["medicine_id"],
                    generic_name=med["generic_name"],
                    brand_names=med.get("brand_names", []),
                    active_ingredients=med.get("active_ingredients", []),
                    strength=med["strength"],
                    dosage_form=med["dosage_form"],
                    route=med.get("route"),
                    manufacturer=med.get("manufacturer"),
                    is_combination=med.get("is_combination", False),
                    source_id=med["source_id"],
                    source_version=med.get("source_version"),
                    verification_status=med.get("verification_status", "verified_reference"),
                )
            )
            counts["medicines"] += 1
        self.db.flush()

        # 4. Interactions
        with (base_dir / "drug_interactions.json").open("r", encoding="utf-8") as f:
            int_data = json.load(f)
        for inter in int_data.get("interactions", []):
            self.db.merge(
                DrugInteractionRecord(
                    interaction_id=inter["interaction_id"],
                    ingredient_a_id=inter["ingredient_a_id"],
                    ingredient_b_id=inter["ingredient_b_id"],
                    severity=inter["severity"],
                    mechanism=inter["mechanism"],
                    explanation=inter["explanation"],
                    evidence_level=inter["evidence_level"],
                    source_id=inter["source_id"],
                    reference_citation=inter.get("reference_citation"),
                )
            )
            counts["interactions"] += 1

        self.db.commit()
        logger.info("Seeded reference DB tables: %s", counts)
        return counts

    def save_safety_alerts(self, safety_report: SafetyCheckResponse) -> int:
        """Persist evidence-backed safety findings for a patient (replaces stale open records)."""
        self.db.query(SafetyAlertRecord).filter(
            SafetyAlertRecord.patient_id == safety_report.patient_id
        ).delete()

        saved = 0
        for dup in safety_report.duplicate_ingredients:
            self.db.add(
                SafetyAlertRecord(
                    patient_id=safety_report.patient_id,
                    alert_category="Duplicate active ingredients",
                    severity=dup.severity.value,
                    title=f"Duplicate Active Ingredient: {dup.ingredient_name}",
                    involved_medicines=dup.involved_medicines,
                    reason=dup.reason,
                    evidence_source=dup.source.source_name,
                    source_id=dup.source.source_id,
                    record_references=[r.model_dump() for r in dup.record_references],
                    review_status=dup.review_status,
                )
            )
            saved += 1

        for inter in safety_report.interactions:
            self.db.add(
                SafetyAlertRecord(
                    patient_id=safety_report.patient_id,
                    alert_category="Documented drug interactions",
                    severity=inter.severity.value,
                    title=f"Documented Interaction: {inter.ingredient_a_name} + {inter.ingredient_b_name}",
                    involved_medicines=inter.involved_medicines,
                    reason=inter.explanation,
                    evidence_source=inter.source.reference_citation or inter.source.source_name,
                    source_id=inter.source.source_id,
                    record_references=[r.model_dump() for r in inter.record_references],
                    review_status=inter.review_status,
                )
            )
            saved += 1

        for flag in safety_report.allergy_flags:
            self.db.add(
                SafetyAlertRecord(
                    patient_id=safety_report.patient_id,
                    alert_category="Allergy cross-check",
                    severity=flag.severity.value,
                    title=f"{flag.allergy_substance} Allergy Cross-Check ({flag.matched_ingredient_name})",
                    involved_medicines=flag.involved_medicines,
                    reason=flag.reason,
                    evidence_source=flag.source.reference_citation or flag.source.source_name,
                    source_id=flag.source.source_id,
                    record_references=[r.model_dump() for r in flag.record_references],
                    review_status=flag.review_status,
                )
            )
            saved += 1

        self.db.commit()
        return saved

    def list_safety_alerts(self, patient_id: str) -> list[SafetyAlertRecord]:
        return (
            self.db.query(SafetyAlertRecord)
            .filter(SafetyAlertRecord.patient_id == patient_id)
            .order_by(SafetyAlertRecord.detected_at.desc())
            .all()
        )
