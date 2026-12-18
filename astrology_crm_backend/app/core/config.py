"""Application configuration management using Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central application settings loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    APP_ENV: str = "development"
    PROJECT_NAME: str = "ideologyby_osho"
    VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"
    API_PREFIX: str | None = None

    DATABASE_URL: str = (
        "postgresql+asyncpg://postgres:postgres@localhost:5432/astrology_crm"
    )
    DATABASE_URL_SYNC: str = (
        "postgresql://postgres:postgres@localhost:5432/astrology_crm"
    )
    PGVECTOR_ENABLED: bool = False
    REDIS_URL: str = "redis://localhost:6379/0"

    SECRET_KEY: str = "dev-secret-key-change-in-production-min-32-chars"
    JWT_SECRET_KEY: str | None = None
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    JWT_ALGORITHM: str = "HS256"

    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    S3_ENDPOINT: str = "http://localhost:9000"
    S3_ENDPOINT_URL: str | None = None
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET_NAME: str = "astrology-crm"
    S3_REGION: str = "us-east-1"

    # Third-party Astrology Providers
    ASTROLOGY_PROVIDER: str = "local_astronomy"
    ASTROLOGY_FALLBACK_PROVIDER: str = ""
    ASTROLOGY_API_BASE_URL: str = "https://json.astrologyapi.com/v1"
    ASTROLOGY_API_USER_ID: str = ""
    ASTROLOGY_API_KEY: str = ""

    PROKERALA_BASE_URL: str = "https://api.prokerala.com"
    PROKERALA_CLIENT_ID: str = ""
    PROKERALA_CLIENT_SECRET: str = ""

    FREE_ASTROLOGY_API_BASE_URL: str = "https://json.freeastrologyapi.com"
    FREE_ASTROLOGY_API_KEY: str = ""

    SWISS_EPHEMERIS_ENABLED: bool = False
    EPHEMERIS_PATH: str = "./ephemeris"

    # OpenAI Configuration
    OPENAI_API_KEY: str = ""
    OPENAI_CHAT_MODEL: str = "gpt-4o-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"

    # Geocoding & Timezone Configuration
    GEOCODING_PROVIDER: str = "local_gazetteer"
    GOOGLE_MAPS_API_KEY: str = ""
    GEONAMES_USERNAME: str = ""

    # Celery & Workers
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # Storage & Computer Vision
    UPLOAD_DIR: str = "./uploads"
    PALM_MODEL_PATH: str = "./trained_models/palm_crease_unet.pt"
    MAX_UPLOAD_SIZE_MB: int = 10
    MAX_IMAGE_SIZE_MB: int | None = None

    # Outbound HTTP & Rate Limiting
    API_TIMEOUT_SECONDS: int = 30
    MAX_API_RETRIES: int = 3
    LOG_LEVEL: str = "INFO"

    # Commerce, Payment & Delivery (Test / Sandbox mode by default)
    RAZORPAY_MODE: str = "sandbox"
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_WEBHOOK_SECRET: str = ""
    WHATSAPP_MODE: str = "sandbox"
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    WHATSAPP_ACCESS_TOKEN: str = ""
    WHATSAPP_API_VERSION: str = "v27.0"
    WHATSAPP_REPORT_TEMPLATE: str = ""
    WHATSAPP_REPORT_TEMPLATE_LANGUAGE: str = "hi"
    EMAIL_MODE: str = "sandbox"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "reports@ideologybyosho.local"
    PUBLIC_BASE_URL: str = "http://127.0.0.1:3000"

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> list[str]:
        """Accept either a list of origins or a comma-separated string."""
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                import json

                parsed = json.loads(stripped)
                if isinstance(parsed, list):
                    return [str(origin).strip() for origin in parsed if str(origin).strip()]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        if isinstance(value, (list, tuple)):
            return [str(origin).strip() for origin in value if str(origin).strip()]
        raise ValueError("CORS_ORIGINS must be a list of strings or comma-separated string")

    @field_validator("LOG_LEVEL")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        """Normalize and validate log level strings."""
        level = value.strip().upper()
        valid_levels = {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG", "NOTSET"}
        if level not in valid_levels:
            raise ValueError(f"LOG_LEVEL must be one of {sorted(valid_levels)}")
        return level

    @property
    def effective_api_prefix(self) -> str:
        """Return configured API prefix supporting both API_PREFIX and API_V1_PREFIX."""
        return self.API_PREFIX or self.API_V1_PREFIX

    @property
    def effective_jwt_secret(self) -> str:
        """Return JWT signing secret supporting JWT_SECRET_KEY or SECRET_KEY."""
        return self.JWT_SECRET_KEY or self.SECRET_KEY

    @property
    def effective_s3_endpoint(self) -> str:
        """Return S3 endpoint supporting S3_ENDPOINT_URL or S3_ENDPOINT."""
        return self.S3_ENDPOINT_URL or self.S3_ENDPOINT

    @property
    def max_upload_size_bytes(self) -> int:
        """Maximum allowed upload size in bytes."""
        limit_mb = self.MAX_IMAGE_SIZE_MB if self.MAX_IMAGE_SIZE_MB is not None else self.MAX_UPLOAD_SIZE_MB
        return limit_mb * 1024 * 1024

    @property
    def upload_path(self) -> Path:
        """Resolved Path object for local file uploads."""
        return Path(self.UPLOAD_DIR)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached singleton Settings instance."""
    return Settings()


settings: Settings = get_settings()
