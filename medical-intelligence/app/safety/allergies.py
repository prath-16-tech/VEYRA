"""Patient allergy cross-check against verified medicine active ingredients."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from app.config import get_settings
from app.logging_config import get_logger
from app.medicines.catalogue import MedicineCatalogue
from app.medicines.normaliser import normalise_text
from app.safety.duplicates import ResolvedMedicationContext
from app.schemas.common import SeverityLevel, SourceReference
from app.schemas.records import PatientAllergyInput
from app.schemas.safety import AllergyFlag, UncertainAllergyNote

logger = get_logger("safety.allergies")

CONFIRMED_ALLERGY_STATUSES = frozenset({"verified", "confirmed"})


class AllergyCrossChecker:
    """Compares confirmed patient allergies against verified medicine ingredients and drug classes."""

    def __init__(
        self,
        catalogue: MedicineCatalogue,
        mappings_path: Optional[Path] = None,
    ) -> None:
        settings = get_settings()
        self.catalogue = catalogue
        self.mappings_path = (
            Path(mappings_path) if mappings_path else settings.data_path / "allergy_mappings.json"
        )
        self.metadata: dict[str, Any] = {}
        self.mappings: list[dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        if not self.mappings_path.exists():
            raise FileNotFoundError(f"Allergy mappings file missing: {self.mappings_path}")
        with self.mappings_path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        self.metadata = payload.get("metadata", {})
        self.mappings = payload.get("mappings", [])
        logger.info("Loaded %d allergy cross-check mappings", len(self.mappings))

    def check(
        self,
        allergies: list[PatientAllergyInput],
        resolved_medications: list[ResolvedMedicationContext],
    ) -> tuple[list[AllergyFlag], list[UncertainAllergyNote]]:
        """
        Cross-check patient allergies against active ingredients of verified medicines.
        Preserves unconfirmed or unmapped allergies explicitly.
        """
        flags: list[AllergyFlag] = []
        uncertain_notes: list[UncertainAllergyNote] = []
        flag_counter = 1

        for allergy in allergies:
            raw_substance = allergy.substance.strip()
            norm_substance = normalise_text(raw_substance)
            status_norm = (allergy.verification_status or "").strip().lower()

            if status_norm not in CONFIRMED_ALLERGY_STATUSES:
                uncertain_notes.append(
                    UncertainAllergyNote(
                        allergy_substance=raw_substance,
                        verification_status=allergy.verification_status,
                        status="unconfirmed_allergy",
                        note=(
                            "Allergy entry is marked unconfirmed/uncertain and is preserved for manual review "
                            "rather than silently dropped or assumed absent."
                        ),
                    )
                )
                continue

            matched_mapping = self._find_mapping(norm_substance)
            direct_ingredient = self.catalogue.find_ingredient_by_name(norm_substance)

            if not matched_mapping and not direct_ingredient:
                uncertain_notes.append(
                    UncertainAllergyNote(
                        allergy_substance=raw_substance,
                        verification_status=allergy.verification_status,
                        status="unmapped_allergy_term",
                        note=(
                            f"Confirmed allergy '{raw_substance}' could not be mapped to a documented "
                            "ingredient or drug class in the prototype registry. Manual review required."
                        ),
                    )
                )
                continue

            seen_hits: set[tuple[str, str]] = set()
            for ctx in resolved_medications:
                if not ctx.normalised.resolved:
                    continue
                for ing in ctx.normalised.active_ingredients:
                    match_type = self._match_ingredient(ing, matched_mapping, direct_ingredient)
                    if not match_type:
                        continue
                    dedup_key = (norm_substance, ing.ingredient_id)
                    if dedup_key in seen_hits:
                        # Collect extra medicine name if already flagged for same allergy+ingredient
                        for existing in flags:
                            if (
                                normalise_text(existing.allergy_substance) == norm_substance
                                and existing.matched_ingredient_id == ing.ingredient_id
                            ):
                                if ctx.display_name not in existing.involved_medicines:
                                    existing.involved_medicines.append(ctx.display_name)
                                if all(
                                    r.record_id != ctx.record_reference.record_id
                                    for r in existing.record_references
                                ):
                                    existing.record_references.append(ctx.record_reference)
                        continue
                    seen_hits.add(dedup_key)

                    source = self._build_source(matched_mapping, ing)
                    severity = (
                        SeverityLevel.MODERATE
                        if match_type == "cross_reactive_class"
                        else SeverityLevel.HIGH
                    )
                    reason = self._build_reason(
                        raw_substance=raw_substance,
                        ing_name=ing.canonical_name,
                        med_name=ctx.display_name,
                        match_type=match_type,
                        mapping=matched_mapping,
                    )

                    flags.append(
                        AllergyFlag(
                            flag_id=f"ALG-FLAG-{flag_counter:03d}",
                            allergy_substance=raw_substance,
                            allergy_verification_status=allergy.verification_status,
                            match_type=match_type,
                            matched_ingredient_id=ing.ingredient_id,
                            matched_ingredient_name=ing.canonical_name,
                            involved_medicines=[ctx.display_name],
                            severity=severity,
                            reason=reason,
                            record_references=[ctx.record_reference],
                            source=source,
                        )
                    )
                    flag_counter += 1

        return flags, uncertain_notes

    def _find_mapping(self, norm_substance: str) -> Optional[dict[str, Any]]:
        for mapping in self.mappings:
            for term in mapping.get("allergy_terms", []):
                norm_term = normalise_text(term)
                if norm_term == norm_substance or norm_term in norm_substance:
                    return mapping
        return None

    def _match_ingredient(self, ing, mapping: Optional[dict[str, Any]], direct_ing) -> Optional[str]:
        if direct_ing and ing.ingredient_id == direct_ing.ingredient_id:
            return "direct_ingredient"
        if mapping:
            if ing.ingredient_id in mapping.get("direct_ingredient_ids", []):
                return "direct_ingredient"
            ing_classes = set(ing.drug_classes)
            if ing_classes.intersection(mapping.get("direct_drug_classes", [])):
                return "drug_class"
            if ing_classes.intersection(mapping.get("cross_reactive_classes", [])):
                return "cross_reactive_class"
        return None

    def _build_source(self, mapping: Optional[dict[str, Any]], ing) -> SourceReference:
        if mapping:
            base = self.catalogue.get_source(mapping["source_id"])
            return SourceReference(
                source_id=mapping["source_id"],
                source_name=base.source_name if base else mapping["source_id"],
                version=self.metadata.get("version"),
                retrieval_date=base.retrieval_date if base else None,
                licence_status=base.licence_status if base else None,
                reference_citation=mapping.get("reference_citation"),
                url=base.url if base else None,
                scope="prototype_curated",
            )
        return ing.source or SourceReference(
            source_id="SRC-NLEM-2022",
            source_name="Active Ingredient Registry (Prototype)",
            scope="prototype_curated",
        )

    def _build_reason(
        self,
        *,
        raw_substance: str,
        ing_name: str,
        med_name: str,
        match_type: str,
        mapping: Optional[dict[str, Any]],
    ) -> str:
        base_note = mapping["explanation"] if mapping else ""
        if match_type == "cross_reactive_class":
            return (
                f"Confirmed allergy '{raw_substance}' has a potential class cross-reactivity caution "
                f"with '{ing_name}' (present in {med_name}). {base_note}"
            ).strip()
        return (
            f"Confirmed allergy '{raw_substance}' matches active ingredient '{ing_name}' "
            f"(present in {med_name}). {base_note}"
        ).strip()
