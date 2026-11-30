from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "Taqwa Education Hub API"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    DATABASE_URL: str = "postgresql+psycopg://taqwa:taqwa@localhost:5432/taqwa_education_hub"

    JWT_SECRET_KEY: str = "dev-insecure-override-in-env-at-least-32-chars"
    JWT_REFRESH_SECRET_KEY: str = "dev-refresh-override-in-env-at-least-32-chars"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"
    COOKIE_DOMAIN: str = ""

    CORS_ORIGINS: str = "http://localhost:3000"

    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 180
    LOGIN_MAX_ATTEMPTS: int = 5
    LOGIN_LOCKOUT_MINUTES: int = 15

    UPLOAD_DIR: str = "./storage/uploads"
    MAX_UPLOAD_SIZE_MB: int = 10

    BACKUP_DIR: str = "./backups"
    BACKUP_RETENTION_DAYS: int = 14

    GOOGLE_CLIENT_ID: str = ""

    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_WEBHOOK_SECRET: str = ""

    WHATSAPP_API_URL: str = ""
    WHATSAPP_API_TOKEN: str = ""
    WHATSAPP_PHONE_NUMBER_ID: str = ""

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def upload_path(self) -> Path:
        path = Path(self.UPLOAD_DIR).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @field_validator("DATABASE_URL")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        # Render / Neon / Supabase supply postgres:// or postgresql://; ensure psycopg v3 driver
        if v.startswith("postgres://"):
            return "postgresql+psycopg://" + v[len("postgres://") :]
        if v.startswith("postgresql://"):
            return "postgresql+psycopg://" + v[len("postgresql://") :]
        return v

    @field_validator("COOKIE_SAMESITE")
    @classmethod
    def validate_samesite(cls, v: str) -> str:
        low = v.lower()
        if low not in {"lax", "strict", "none"}:
            raise ValueError("COOKIE_SAMESITE must be lax, strict, or none")
        return low

    @model_validator(mode="after")
    def enforce_production_security(self) -> "Settings":
        if self.ENVIRONMENT.lower() == "production":
            self.DEBUG = False
            self.COOKIE_SECURE = True
            if (
                len(self.JWT_SECRET_KEY) < 32
                or "CHANGE_ME" in self.JWT_SECRET_KEY
                or "dev-insecure" in self.JWT_SECRET_KEY
            ):
                raise ValueError("Production requires a strong random JWT_SECRET_KEY (>= 32 chars)")
            if (
                len(self.JWT_REFRESH_SECRET_KEY) < 32
                or "CHANGE_ME" in self.JWT_REFRESH_SECRET_KEY
                or "dev-refresh" in self.JWT_REFRESH_SECRET_KEY
            ):
                raise ValueError("Production requires a strong random JWT_REFRESH_SECRET_KEY (>= 32 chars)")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
