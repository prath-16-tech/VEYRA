"""Structured, extensible, Pandas-backed Medicine Catalogue with full provenance."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from app.config import get_settings
from app.logging_config import get_logger
from app.medicines.normaliser import normalise_dosage_form, normalise_text, strip_embedded_strength
from app.schemas.common import SourceReference
from app.schemas.medicines import IngredientEntry, MedicineCatalogueItem

logger = get_logger("medicines.catalogue")


class MedicineCatalogue:
    """In-memory + Pandas searchable medicine and active-ingredient reference catalogue."""

    def __init__(
        self,
        data_dir: Optional[Path] = None,
        source_metadata_path: Optional[Path] = None,
    ) -> None:
        settings = get_settings()
        self.data_dir = Path(data_dir) if data_dir else settings.data_path
        self.source_metadata_path = (
            Path(source_metadata_path) if source_metadata_path else settings.source_metadata_file
        )

        self.sources: dict[str, SourceReference] = {}
        self.ingredients: dict[str, IngredientEntry] = {}
        self.ingredient_synonym_index: dict[str, IngredientEntry] = {}
        self.items: list[MedicineCatalogueItem] = []
        self.items_by_id: dict[str, MedicineCatalogueItem] = {}
        self.alias_index: dict[str, list[MedicineCatalogueItem]] = {}
        self.metadata: dict[str, Any] = {}
        self.dataframe: pd.DataFrame = pd.DataFrame()

        self._load_all()

    def _load_json(self, path: Path) -> dict[str, Any]:
        if not path.exists():
            raise FileNotFoundError(f"Required catalogue file missing: {path}")
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    def _load_all(self) -> None:
        # 1. Load source provenance registry
        src_payload = self._load_json(self.source_metadata_path)
        for src in src_payload.get("sources", []):
            ref = SourceReference(
                source_id=src["source_id"],
                source_name=src["name"],
                version=src.get("version"),
                retrieval_date=src.get("retrieval_date"),
                licence_status=src.get("licence_status"),
                url=src.get("url"),
                scope="prototype_curated",
            )
            self.sources[ref.source_id] = ref

        # 2. Load canonical active ingredients
        ing_payload = self._load_json(self.data_dir / "ingredients.json")
        for raw_ing in ing_payload.get("ingredients", []):
            source = self.sources.get(raw_ing["source_id"])
            entry = IngredientEntry(**raw_ing, source=source)
            self.ingredients[entry.ingredient_id] = entry
            for syn in [entry.canonical_name, *entry.international_synonyms]:
                self.ingredient_synonym_index[normalise_text(syn)] = entry

        # 3. Load medicine catalogue entries
        cat_payload = self._load_json(self.data_dir / "medicine_catalogue.json")
        self.metadata = cat_payload.get("metadata", {})
        for raw_med in cat_payload.get("medicines", []):
            self.add_medicine_dict(raw_med, rebuild_df=False)

        self._rebuild_dataframe()
        logger.info(
            "Loaded MedicineCatalogue: %d medicines, %d ingredients, %d sources",
            len(self.items),
            len(self.ingredients),
            len(self.sources),
        )

    def add_medicine_dict(self, raw_med: dict[str, Any], rebuild_df: bool = True) -> MedicineCatalogueItem:
        """Add or register a validated medicine entry dynamically (extensible hook)."""
        source = self.sources.get(raw_med["source_id"])
        search_terms = self._build_search_terms(
            raw_med["generic_name"],
            raw_med.get("brand_names", []),
            raw_med.get("strength", ""),
        )
        item = MedicineCatalogueItem(
            **raw_med,
            source=source,
            normalised_search_terms=search_terms,
        )
        if item.medicine_id in self.items_by_id:
            self.items = [m for m in self.items if m.medicine_id != item.medicine_id]
        self.items.append(item)
        self.items_by_id[item.medicine_id] = item
        self._index_item_aliases(item)
        if rebuild_df:
            self._rebuild_dataframe()
        return item

    def _build_search_terms(self, generic: str, brands: list[str], strength: str) -> list[str]:
        terms: set[str] = set()
        for raw in [generic, *brands]:
            norm = normalise_text(raw)
            if norm:
                terms.add(norm)
            stripped = strip_embedded_strength(raw)
            if stripped:
                terms.add(stripped)
        if generic and strength:
            terms.add(normalise_text(f"{generic} {strength}"))
        return sorted(terms)

    def _index_item_aliases(self, item: MedicineCatalogueItem) -> None:
        alias_keys = set()
        for raw in [item.generic_name, *item.brand_names]:
            norm = normalise_text(raw)
            if norm:
                alias_keys.add(norm)
            stripped = strip_embedded_strength(raw)
            if stripped:
                alias_keys.add(stripped)
        for key in alias_keys:
            bucket = self.alias_index.setdefault(key, [])
            if all(existing.medicine_id != item.medicine_id for existing in bucket):
                bucket.append(item)

    def _rebuild_dataframe(self) -> None:
        rows = [
            {
                "medicine_id": m.medicine_id,
                "generic_name": m.generic_name,
                "generic_norm": normalise_text(m.generic_name),
                "brands_joined": " | ".join(m.brand_names),
                "brands_norm": " | ".join(normalise_text(b) for b in m.brand_names),
                "ingredient_ids": [i.ingredient_id for i in m.active_ingredients],
                "ingredients_joined": " + ".join(i.name for i in m.active_ingredients),
                "strength": m.strength,
                "dosage_form": normalise_dosage_form(m.dosage_form) or m.dosage_form,
                "is_combination": m.is_combination,
                "source_id": m.source_id,
            }
            for m in self.items
        ]
        self.dataframe = pd.DataFrame(rows)

    def get_source(self, source_id: str) -> Optional[SourceReference]:
        return self.sources.get(source_id)

    def get_ingredient(self, ingredient_id: str) -> Optional[IngredientEntry]:
        return self.ingredients.get(ingredient_id)

    def find_ingredient_by_name(self, name: str) -> Optional[IngredientEntry]:
        return self.ingredient_synonym_index.get(normalise_text(name))

    def get_by_id(self, medicine_id: str) -> Optional[MedicineCatalogueItem]:
        return self.items_by_id.get(medicine_id)

    def find_exact_alias(self, normalised_name: str) -> list[MedicineCatalogueItem]:
        return list(self.alias_index.get(normalised_name, []))

    def search(
        self,
        query: str,
        *,
        dosage_form: Optional[str] = None,
        combination_only: Optional[bool] = None,
        limit: int = 20,
    ) -> list[MedicineCatalogueItem]:
        """Normalised substring/token catalogue search backed by Pandas."""
        if self.dataframe.empty:
            return []
        df = self.dataframe
        if dosage_form:
            norm_form = normalise_dosage_form(dosage_form)
            df = df[df["dosage_form"] == norm_form]
        if combination_only is True:
            df = df[df["is_combination"]]
        elif combination_only is False:
            df = df[~df["is_combination"]]

        q_norm = normalise_text(query)
        if not q_norm:
            return [self.items_by_id[mid] for mid in df["medicine_id"].head(limit).tolist()]

        tokens = [t for t in q_norm.split() if len(t) > 1 or t.isdigit()]
        # Also search international ingredient synonyms (e.g., "acetaminophen" -> ING-PARACETAMOL)
        syn_ing = self.find_ingredient_by_name(q_norm) or self.find_ingredient_by_name(
            strip_embedded_strength(q_norm)
        )

        def _row_matches(row: pd.Series) -> bool:
            haystack = f"{row['generic_norm']} {row['brands_norm']} {row['ingredients_joined'].lower()} {row['strength'].lower()}"
            if q_norm in haystack:
                return True
            if syn_ing and syn_ing.ingredient_id in row["ingredient_ids"]:
                return True
            if tokens and all(tok in haystack for tok in tokens):
                return True
            return False

        matched_ids = df[df.apply(_row_matches, axis=1)]["medicine_id"].head(limit).tolist()
        return [self.items_by_id[mid] for mid in matched_ids]
