"""Environment-driven configuration for VEYRA Medical Intelligence."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

MODULE_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    APP_NAME: str = "VEYRA Medical Intelligence Service"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = f"sqlite:///{(MODULE_ROOT / 'veyra_medical_intelligence.db').as_posix()}"
    USE_DATABASE: bool = False

    DATA_DIR: str = str(MODULE_ROOT / "data" / "processed")
    SOURCE_METADATA_PATH: str = str(MODULE_ROOT / "data" / "source_metadata" / "sources_and_licences.json")

    MATCH_HIGH_CONFIDENCE_THRESHOLD: float = 88.0
    MATCH_CANDIDATE_THRESHOLD: float = 62.0
    MATCH_AMBIGUITY_MARGIN: float = 6.0
    MATCH_MAX_CANDIDATES: int = 5

    # Emergency HealthPass token & QR payload defaults (no patient data is ever placed in QR)
    EMERGENCY_QR_BASE_URL: str = ""
    EMERGENCY_DEFAULT_TTL_MINUTES: int = 60
    EMERGENCY_MAX_TTL_MINUTES: int = 1440

    CORS_ALLOWED_ORIGINS: str = "http://localhost:5173,http://localhost:3000,http://localhost:8000"
    HOST: str = "0.0.0.0"
    PORT: int = 8002

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ALLOWED_ORIGINS.split(",") if origin.strip()]

    @property
    def data_path(self) -> Path:
        p = Path(self.DATA_DIR)
        return p if p.is_absolute() else (MODULE_ROOT / p).resolve()

    @property
    def source_metadata_file(self) -> Path:
        p = Path(self.SOURCE_METADATA_PATH)
        return p if p.is_absolute() else (MODULE_ROOT / p).resolve()


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
