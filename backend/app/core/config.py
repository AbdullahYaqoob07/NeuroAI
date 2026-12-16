"""Environment-driven application configuration using pydantic-settings."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import EmailStr, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated runtime configuration loaded exclusively from environment / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "NeuroAI Backend API"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    # Database (PostgreSQL 18 + asyncpg)
    database_url: str = (
        "postgresql+asyncpg://neuro_app:CHANGE_ME@127.0.0.1:5432/neuroai_dev"
    )
    database_migration_url: str | None = None
    test_database_url: str | None = None

    # Connection Pool
    db_pool_size: int = Field(default=10, ge=1, le=100)
    db_max_overflow: int = Field(default=20, ge=0, le=100)
    db_pool_timeout_seconds: int = Field(default=30, ge=1, le=120)
    db_pool_recycle_seconds: int = Field(default=1800, ge=60, le=86400)
    db_echo: bool = False
    db_auto_migrate: bool = True

    # Cryptography & Tokens
    jwt_secret_key: SecretStr = Field(min_length=32)
    otp_hmac_secret_key: SecretStr = Field(min_length=32)
    session_hmac_secret_key: SecretStr = Field(min_length=32)
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    jwt_issuer: str = "neuroai-api"
    jwt_audience: str = "neuroai-web"

    # Session & Token Lifetimes
    access_token_expire_minutes: int = Field(default=15, ge=1, le=60)
    student_session_idle_days: int = Field(default=7, ge=1, le=30)
    student_session_absolute_days: int = Field(default=30, ge=1, le=90)
    staff_session_idle_minutes: int = Field(default=30, ge=5, le=240)
    staff_session_absolute_hours: int = Field(default=12, ge=1, le=24)

    # Passwordless OTP Controls (DB enforces attempt_count BETWEEN 0 AND 5)
    otp_code_length: int = Field(default=6, ge=6, le=6)
    otp_ttl_seconds: int = Field(default=600, ge=60, le=900)
    otp_max_attempts: int = Field(default=5, ge=1, le=5)
    otp_resend_cooldown_seconds: int = Field(default=60, ge=0, le=300)
    otp_max_requests_per_dest_hour: int = Field(default=5, ge=1, le=50)
    otp_max_requests_per_dest_day: int = Field(default=10, ge=1, le=100)
    otp_max_requests_per_ip_hour: int = Field(default=20, ge=1, le=200)

    # OTP Delivery & External HTTP
    otp_delivery_provider: Literal["console", "mailpit", "postmark"] = "console"
    mailpit_smtp_host: str = "127.0.0.1"
    mailpit_smtp_port: int = Field(default=1025, ge=1, le=65535)
    mailpit_from_email: EmailStr = "no-reply@neuroai.example"
    postmark_server_token: SecretStr | None = None
    postmark_from_email: str = "no-reply@neuroai.example"
    postmark_api_url: str = "https://api.postmarkapp.com/email"
    external_http_timeout_seconds: float = Field(default=5.0, ge=1.0, le=30.0)

    # Pagination
    default_page_size: int = Field(default=20, ge=1, le=100)
    max_page_size: int = Field(default=100, ge=1, le=500)

    # Bootstrap Seed (CLI only)
    seed_super_admin_email: str = "owner@neuroai.example"
    seed_super_admin_first_name: str = Field(default="Imran", min_length=1, max_length=120)
    seed_super_admin_last_name: str = Field(default="Siddiqui", max_length=120)

    @field_validator("database_url", "database_migration_url", "test_database_url")
    @classmethod
    def _validate_asyncpg_scheme(cls, value: str | None) -> str | None:
        if value is not None and not value.startswith("postgresql+asyncpg://"):
            raise ValueError(
                "Database URL must use the 'postgresql+asyncpg://' driver scheme."
            )
        return value

    @model_validator(mode="after")
    def _validate_cross_fields(self) -> Settings:
        if self.default_page_size > self.max_page_size:
            raise ValueError("default_page_size cannot exceed max_page_size.")
        if self.student_session_idle_days > self.student_session_absolute_days:
            raise ValueError(
                "student_session_idle_days cannot exceed student_session_absolute_days."
            )
        if self.staff_session_idle_minutes > self.staff_session_absolute_hours * 60:
            raise ValueError(
                "staff_session_idle_minutes cannot exceed staff_session_absolute_hours."
            )
        if self.otp_delivery_provider == "postmark" and not self.postmark_server_token:
            raise ValueError(
                "POSTMARK_SERVER_TOKEN is required when OTP_DELIVERY_PROVIDER=postmark."
            )
        if self.app_env == "production":
            if self.otp_delivery_provider == "mailpit":
                raise ValueError("Mailpit OTP delivery is for local testing only.")
            for field_name in (
                "jwt_secret_key",
                "otp_hmac_secret_key",
                "session_hmac_secret_key",
            ):
                secret_val = getattr(self, field_name).get_secret_value()
                if "CHANGE_ME" in secret_val:
                    raise ValueError(
                        f"{field_name.upper()} must not use a placeholder value in production."
                    )
        return self

    @property
    def effective_migration_database_url(self) -> str:
        return self.database_migration_url or self.database_url


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton Settings instance."""
    return Settings()  # type: ignore[call-arg]
