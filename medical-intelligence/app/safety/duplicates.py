"""Duplicate active ingredient detection across verified medicines."""

from __future__ import annotations

from dataclasses import dataclass

from app.schemas.common import RecordReference, SeverityLevel, SourceReference
from app.schemas.medicines import IngredientEntry, NormalisedMedicineResult
from app.schemas.safety import DuplicateIngredientFlag


@dataclass
class ResolvedMedicationContext:
    """Verified medicine linked to its canonical ingredients and source record."""

    display_name: str
    normalised: NormalisedMedicineResult
    record_reference: RecordReference


def detect_duplicate_ingredients(
    resolved_medications: list[ResolvedMedicationContext],
) -> list[DuplicateIngredientFlag]:
    """
    Identify cases where 2 or more distinct verified medicine entries share
    the same canonical active ingredient (including brand aliases and FDCs).
    """
    by_ingredient: dict[str, tuple[IngredientEntry, list[ResolvedMedicationContext]]] = {}

    for ctx in resolved_medications:
        if not ctx.normalised.resolved:
            continue
        seen_in_this_med: set[str] = set()
        for ing in ctx.normalised.active_ingredients:
            if ing.ingredient_id in seen_in_this_med:
                continue
            seen_in_this_med.add(ing.ingredient_id)
            if ing.ingredient_id not in by_ingredient:
                by_ingredient[ing.ingredient_id] = (ing, [])
            by_ingredient[ing.ingredient_id][1].append(ctx)

    flags: list[DuplicateIngredientFlag] = []
    for idx, (ingredient_id, (ing, contexts)) in enumerate(sorted(by_ingredient.items()), start=1):
        # Count distinct medicine entries (different display name, medicine_id, or record_id)
        unique_entries: dict[tuple[str, str, str], ResolvedMedicationContext] = {}
        for ctx in contexts:
            key = (
                ctx.record_reference.record_id,
                ctx.normalised.matched_medicine_id or ctx.display_name.lower(),
                ctx.display_name.lower(),
            )
            unique_entries[key] = ctx

        if len(unique_entries) < 2:
            continue

        med_list = list(unique_entries.values())
        involved_names = list(dict.fromkeys(c.display_name for c in med_list))
        # Deduplicate record references
        ref_map = {c.record_reference.record_id: c.record_reference for c in med_list}
        source = ing.source or SourceReference(
            source_id="SRC-NLEM-2022",
            source_name="Active Ingredient Normalization Registry (Prototype)",
            scope="prototype_curated",
        )

        # Higher severity when duplicate ingredient is a narrow-margin or hepatotoxic analgesic/NSAID/anticoagulant
        high_risk_ids = {"ING-PARACETAMOL", "ING-WARFARIN", "ING-METHOTREXATE", "ING-IBUPROFEN", "ING-DICLOFENAC"}
        severity = SeverityLevel.HIGH if ingredient_id in high_risk_ids else SeverityLevel.MODERATE

        reason = (
            f"{len(med_list)} verified medicine entries contain the same canonical active ingredient "
            f"'{ing.canonical_name}' ({ingredient_id}): {', '.join(involved_names)}. "
            "Review combined dosing with a prescribing doctor or pharmacist."
        )

        flags.append(
            DuplicateIngredientFlag(
                flag_id=f"DUP-{idx:03d}-{ingredient_id}",
                ingredient_id=ingredient_id,
                ingredient_name=ing.canonical_name,
                severity=severity,
                involved_medicines=involved_names,
                record_references=list(ref_map.values()),
                reason=reason,
                source=source,
            )
        )

    return flags
