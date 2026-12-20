"""Shared service container & FastAPI dependency providers."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from app.medicines.catalogue import MedicineCatalogue
from app.medicines.matcher import MedicineMatcher
from app.medicines.normaliser import IngredientNormaliser
from app.prescriptions.service import PrescriptionComparisonService
from app.safety.allergies import AllergyCrossChecker
from app.safety.engine import SafetyEngine
from app.safety.interactions import InteractionChecker
from app.summary.service import BilingualSummaryService
from app.timeline.service import TimelineService


@dataclass
class ServiceContainer:
    """Holds singleton instances of all Person 04 domain services."""

    catalogue: MedicineCatalogue
    normaliser: IngredientNormaliser
    matcher: MedicineMatcher
    interaction_checker: InteractionChecker
    allergy_checker: AllergyCrossChecker
    safety_engine: SafetyEngine
    timeline_service: TimelineService
    prescription_service: PrescriptionComparisonService
    summary_service: BilingualSummaryService


@lru_cache
def get_services() -> ServiceContainer:
    """Build and cache the Medical Intelligence service container."""
    catalogue = MedicineCatalogue()
    normaliser = IngredientNormaliser(catalogue)
    matcher = MedicineMatcher(catalogue)
    interaction_checker = InteractionChecker(catalogue)
    allergy_checker = AllergyCrossChecker(catalogue)
    safety_engine = SafetyEngine(
        catalogue=catalogue,
        normaliser=normaliser,
        interaction_checker=interaction_checker,
        allergy_checker=allergy_checker,
    )
    timeline_service = TimelineService()
    prescription_service = PrescriptionComparisonService(normaliser)
    summary_service = BilingualSummaryService(timeline_service)
    return ServiceContainer(
        catalogue=catalogue,
        normaliser=normaliser,
        matcher=matcher,
        interaction_checker=interaction_checker,
        allergy_checker=allergy_checker,
        safety_engine=safety_engine,
        timeline_service=timeline_service,
        prescription_service=prescription_service,
        summary_service=summary_service,
    )
