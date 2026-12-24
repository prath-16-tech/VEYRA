from fastapi import APIRouter

from app.api.v1.endpoints import (
    audit,
    auth,
    clinical,
    consents,
    doctors,
    documents,
    health,
    healthpass,
    intelligence,
    ocr,
    patients,
    records,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(patients.router)
api_router.include_router(doctors.router)
api_router.include_router(documents.router)
api_router.include_router(ocr.router)
api_router.include_router(records.router)
api_router.include_router(consents.router)
api_router.include_router(audit.router)
api_router.include_router(intelligence.router)
api_router.include_router(clinical.router)
api_router.include_router(healthpass.router)
