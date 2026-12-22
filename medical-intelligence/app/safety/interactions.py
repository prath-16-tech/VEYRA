"""Reference-backed pairwise drug interaction checker (no LLM guesses; unknown != safe)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from app.config import get_settings
from app.logging_config import get_logger
from app.medicines.catalogue import MedicineCatalogue
from app.safety.duplicates import ResolvedMedicationContext
from app.schemas.common import InteractionCheckStatus, SeverityLevel, SourceReference
from app.schemas.safety import InteractionFinding, UnknownInteractionPair

logger = get_logger("safety.interactions")


class InteractionChecker:
    """Checks verified medicine active ingredients strictly against a documented reference dataset."""

    def __init__(
        self,
        catalogue: MedicineCatalogue,
        interactions_path: Optional[Path] = None,
    ) -> None:
        settings = get_settings()
        self.catalogue = catalogue
        self.interactions_path = (
            Path(interactions_path)
            if interactions_path
            else settings.data_path / "drug_interactions.json"
        )
        self.metadata: dict[str, Any] = {}
        self.interactions_by_pair: dict[frozenset[str], dict[str, Any]] = {}
        self._load()

    def _load(self) -> None:
        if not self.interactions_path.exists():
            raise FileNotFoundError(f"Interactions reference file missing: {self.interactions_path}")
        with self.interactions_path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        self.metadata = payload.get("metadata", {})
        for entry in payload.get("interactions", []):
            pair = frozenset([entry["ingredient_a_id"], entry["ingredient_b_id"]])
            self.interactions_by_pair[pair] = entry
        logger.info("Loaded %d reference drug interactions", len(self.interactions_by_pair))

    def check(
        self,
        resolved_medications: list[ResolvedMedicationContext],
    ) -> tuple[list[InteractionFinding], list[UnknownInteractionPair]]:
        """
        Evaluate all unique active-ingredient pairs present across verified medicines.

        Returns:
            (matched_findings, unknown_pairs)
        Note: Every pair without a reference entry is returned in `unknown_pairs`,
        never silently marked as safe.
        """
        ing_to_contexts: dict[str, list[ResolvedMedicationContext]] = {}
        for ctx in resolved_medications:
            if not ctx.normalised.resolved:
                continue
            for ing in ctx.normalised.active_ingredients:
                ing_to_contexts.setdefault(ing.ingredient_id, []).append(ctx)

        ing_ids = sorted(ing_to_contexts.keys())
        findings: list[InteractionFinding] = []
        unknown_pairs: list[UnknownInteractionPair] = []

        for i in range(len(ing_ids)):
            for j in range(i + 1, len(ing_ids)):
                id_a, id_b = ing_ids[i], ing_ids[j]
                pair = frozenset([id_a, id_b])
                ctxs_a = ing_to_contexts[id_a]
                ctxs_b = ing_to_contexts[id_b]
                involved_meds = list(dict.fromkeys(c.display_name for c in [*ctxs_a, *ctxs_b]))
                ing_a = self.catalogue.get_ingredient(id_a)
                ing_b = self.catalogue.get_ingredient(id_b)
                name_a = ing_a.canonical_name if ing_a else id_a
                name_b = ing_b.canonical_name if ing_b else id_b

                entry = self.interactions_by_pair.get(pair)
                if entry is None:
                    unknown_pairs.append(
                        UnknownInteractionPair(
                            ingredient_a_id=id_a,
                            ingredient_a_name=name_a,
                            ingredient_b_id=id_b,
                            ingredient_b_name=name_b,
                            involved_medicines=involved_meds,
                            status=InteractionCheckStatus.UNKNOWN,
                        )
                    )
                    continue

                base_src = self.catalogue.get_source(entry["source_id"])
                source = SourceReference(
                    source_id=entry["source_id"],
                    source_name=base_src.source_name if base_src else entry["source_id"],
                    version=self.metadata.get("version"),
                    retrieval_date=base_src.retrieval_date if base_src else None,
                    licence_status=base_src.licence_status if base_src else None,
                    reference_citation=entry.get("reference_citation"),
                    url=base_src.url if base_src else None,
                    scope="prototype_curated",
                )
                ref_map = {c.record_reference.record_id: c.record_reference for c in [*ctxs_a, *ctxs_b]}

                findings.append(
                    InteractionFinding(
                        interaction_id=entry["interaction_id"],
                        ingredient_a_id=id_a,
                        ingredient_a_name=name_a,
                        ingredient_b_id=id_b,
                        ingredient_b_name=name_b,
                        involved_medicines=involved_meds,
                        severity=SeverityLevel(entry["severity"]),
                        status=InteractionCheckStatus.MATCHED_REFERENCE,
                        mechanism=entry["mechanism"],
                        explanation=entry["explanation"],
                        evidence_level=entry["evidence_level"],
                        record_references=list(ref_map.values()),
                        source=source,
                    )
                )

        return findings, unknown_pairs
