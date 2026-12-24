from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "VEYRA Healthcare API"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Local application role; supply its password only through the ignored backend/.env.
    DATABASE_URL: str = "postgresql+psycopg://veyra_app@127.0.0.1:5432/veyra_db"

    JWT_SECRET_KEY: str = "dev-secret-key-change-in-production-min-32-chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_MIME_TYPES: str = "application/pdf,image/jpeg,image/png"

    OCR_SERVICE_URL: str = ""
    OCR_USE_MOCK: bool = False
    MEDICAL_INTELLIGENCE_URL: str = ""
    MEDICAL_INTELLIGENCE_USE_MOCK: bool = False
    EMERGENCY_DEFAULT_TTL_MINUTES: int = 60
    EMERGENCY_MAX_TTL_MINUTES: int = 1440
    EMERGENCY_QR_BASE_URL: str = "http://localhost:8000/api/v1/emergency"

    @model_validator(mode="after")
    def require_live_integrations_in_production(self):
        if self.ENVIRONMENT.lower() == "production":
            if self.OCR_USE_MOCK or self.MEDICAL_INTELLIGENCE_USE_MOCK:
                raise ValueError("Mock OCR and Medical Intelligence adapters are forbidden in production.")
            if not self.OCR_SERVICE_URL or not self.MEDICAL_INTELLIGENCE_URL:
                raise ValueError("Production requires OCR_SERVICE_URL and MEDICAL_INTELLIGENCE_URL.")
            if self.JWT_SECRET_KEY.startswith("dev-secret-key"):
                raise ValueError("Production requires a unique JWT_SECRET_KEY.")
        return self

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @property
    def allowed_mime_types_list(self) -> List[str]:
        return [m.strip().lower() for m in self.ALLOWED_MIME_TYPES.split(",") if m.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def upload_dir_path(self) -> Path:
        path = Path(self.UPLOAD_DIR)
        return path if path.is_absolute() else Path(__file__).resolve().parents[2] / path


@lru_cache
def get_settings() -> Settings:
    return Settings()
