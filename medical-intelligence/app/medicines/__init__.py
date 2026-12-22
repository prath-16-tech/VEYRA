"""Medicine catalogue, normalisation, and RapidFuzz OCR matching package."""

from app.medicines.catalogue import MedicineCatalogue
from app.medicines.matcher import MedicineMatcher, match_ocr_medicine
from app.medicines.normaliser import (
    IngredientNormaliser,
    compare_strengths,
    extract_strength_components,
    normalise_dosage_form,
    normalise_ocr_confusables,
    normalise_text,
)

__all__ = [
    "MedicineCatalogue",
    "MedicineMatcher",
    "IngredientNormaliser",
    "match_ocr_medicine",
    "normalise_text",
    "normalise_ocr_confusables",
    "normalise_dosage_form",
    "extract_strength_components",
    "compare_strengths",
]
