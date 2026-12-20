"""FastAPI entrypoint for VEYRA Person 04 — Medical Intelligence, Safety & Records."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.config import get_settings
from app.logging_config import configure_logging


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "VEYRA Person 04 — Documented prototype medicine catalogue, RapidFuzz OCR matching, "
            "active ingredient normalisation, duplicate/interaction/allergy safety checks, "
            "verified chronological timeline, and deterministic bilingual (EN/HI) summaries. "
            "Not a diagnostic or prescribing system."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    app.include_router(api_router)
    return app


app = create_app()
