"""API router aggregation."""

from fastapi import APIRouter

from app.api.endpoints import analysis, health, medicines, safety

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(medicines.router)
api_router.include_router(safety.router)
api_router.include_router(analysis.router)
