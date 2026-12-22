"""Health & provenance metadata endpoints."""

from fastapi import APIRouter, Depends

from app.api.dependencies import ServiceContainer, get_services
from app.config import get_settings
from app.schemas.common import MEDICAL_DISCLAIMER_EN, PROTOTYPE_SCOPE_NOTE

router = APIRouter(tags=["Health & Provenance"])


@router.get("/health")
def health_check(services: ServiceContainer = Depends(get_services)):
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "catalogue_medicines": len(services.catalogue.items),
        "ingredients": len(services.catalogue.ingredients),
        "documented_interactions": len(services.interaction_checker.interactions_by_pair),
        "allergy_mappings": len(services.allergy_checker.mappings),
        "scope": "prototype_curated",
        "disclaimer": MEDICAL_DISCLAIMER_EN,
    }


@router.get("/api/v1/sources")
def list_data_sources(services: ServiceContainer = Depends(get_services)):
    """Return documented catalogue sources, versions, retrieval dates, and licence notes."""
    return {
        "sources": [src.model_dump() for src in services.catalogue.sources.values()],
        "prototype_scope": PROTOTYPE_SCOPE_NOTE,
    }
