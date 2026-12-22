"""Medicine catalogue, RapidFuzz OCR matching, and ingredient normalisation endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import ServiceContainer, get_services
from app.schemas.common import PROTOTYPE_SCOPE_NOTE
from app.schemas.medicines import (
    CatalogueSearchResponse,
    IngredientEntry,
    MedicineCatalogueItem,
    NormaliseMedicineRequest,
    NormalisedMedicineResult,
    OCRMatchRequest,
    OCRMatchResponse,
)

router = APIRouter(prefix="/api/v1", tags=["Medicines & OCR Matching"])


@router.get("/medicines/search", response_model=CatalogueSearchResponse)
def search_medicines(
    q: str = Query(default="", description="Generic name, brand alias, or ingredient synonym"),
    dosage_form: Optional[str] = Query(default=None),
    combination_only: Optional[bool] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=50),
    services: ServiceContainer = Depends(get_services),
):
    results = services.catalogue.search(
        q,
        dosage_form=dosage_form,
        combination_only=combination_only,
        limit=limit,
    )
    return CatalogueSearchResponse(
        query=q,
        total_results=len(results),
        results=results,
        prototype_scope=PROTOTYPE_SCOPE_NOTE,
    )


@router.get("/medicines/fuzzy-search", response_model=OCRMatchResponse)
def fuzzy_search_medicines(
    q: str = Query(min_length=1, description="Potentially misspelled brand or generic name"),
    strength: Optional[str] = Query(default=None),
    dosage_form: Optional[str] = Query(default=None),
    max_candidates: int = Query(default=5, ge=1, le=20),
    services: ServiceContainer = Depends(get_services),
):
    return services.matcher.search_fuzzy(
        q,
        strength=strength,
        dosage_form=dosage_form,
        max_candidates=max_candidates,
    )


@router.get("/medicines/{medicine_id}", response_model=MedicineCatalogueItem)
def get_medicine_detail(
    medicine_id: str,
    services: ServiceContainer = Depends(get_services),
):
    item = services.catalogue.get_by_id(medicine_id)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Medicine '{medicine_id}' not found in prototype catalogue.",
        )
    return item


@router.get("/ingredients", response_model=list[IngredientEntry])
def list_ingredients(services: ServiceContainer = Depends(get_services)):
    return sorted(services.catalogue.ingredients.values(), key=lambda i: i.ingredient_id)


@router.post("/medicines/match-ocr", response_model=OCRMatchResponse)
def match_ocr_medicine_endpoint(
    payload: OCRMatchRequest,
    services: ServiceContainer = Depends(get_services),
):
    """
    Reusable endpoint for Person 03 (OCR Engine).
    Returns ranked candidates with scores, explanations, ingredients, and `pending` verification status.
    Never automatically confirms an OCR candidate.
    """
    return services.matcher.match_ocr_candidate(payload)


@router.post("/medicines/normalise", response_model=NormalisedMedicineResult)
def normalise_medicine_endpoint(
    payload: NormaliseMedicineRequest,
    services: ServiceContainer = Depends(get_services),
):
    return services.normaliser.normalise_medicine(
        medicine_id=payload.medicine_id,
        medicine_name=payload.medicine_name,
        strength=payload.strength,
        dosage_form=payload.dosage_form,
        is_verified=payload.is_verified,
    )
