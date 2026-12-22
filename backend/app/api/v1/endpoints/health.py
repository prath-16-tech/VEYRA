from fastapi import APIRouter, HTTPException, status

from app.db.database import check_database_connection

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", summary="API health check")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "veyra-backend"}


@router.get("/database", summary="Database connectivity check")
def database_health_check() -> dict[str, str]:
    try:
        check_database_connection()
        return {"status": "ok", "database": "connected"}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database connection failed: {exc}",
        )
