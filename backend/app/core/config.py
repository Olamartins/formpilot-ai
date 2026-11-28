"""Application configuration.

All configuration and secrets come from environment variables (or a local .env
file in development). Nothing secret is hardcoded here; defaults are only safe
development values.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BACKEND_DIR / ".env", BACKEND_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- General ---
    app_name: str = "FormPilot AI"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    api_prefix: str = "/api/v1"
    frontend_url: str = "http://localhost:3000"
    # Public origin that serves /api (the Next.js proxy in the default setup, so cookies are first-party).
    backend_public_url: str = "http://localhost:3000"
    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=lambda: ["http://localhost:3000"])

    # --- Security ---
    secret_key: str = "dev-insecure-secret-change-me"
    # Fernet key (urlsafe base64, 32 bytes) used to encrypt OAuth tokens at rest.
    token_encryption_key: str = ""
    access_token_ttl_minutes: int = 60 * 24 * 7
    email_token_ttl_hours: int = 24
    password_reset_ttl_minutes: int = 60
    cookie_name: str = "fp_session"
    cookie_secure: bool = False
    rate_limit_auth_per_minute: int = 10
    rate_limit_default_per_minute: int = 120

    # --- Database ---
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'formpilot_dev.db').as_posix()}"

    # --- Storage ---
    storage_backend: Literal["local"] = "local"
    storage_dir: str = str(BACKEND_DIR / "storage")

    # --- Upload limits ---
    max_upload_mb: int = 15
    max_pdf_pages: int = 100
    max_documents_per_conversion: int = 1

    # --- AI ---
    # "anthropic" uses the Claude API; "heuristic" is the offline rule-based engine.
    ai_provider: Literal["anthropic", "heuristic"] = "heuristic"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-opus-5-5"
    ai_timeout_seconds: float = 180.0
    ai_max_retries: int = 2
    ai_max_input_chars: int = 400_000
    ai_max_output_tokens: int = 64_000
    # USD per million tokens, used for cost monitoring only.
    ai_input_cost_per_mtok: float = 4.0
    ai_output_cost_per_mtok: float = 20.0
    low_confidence_threshold: float = 0.7

    # --- OCR ---
    ocr_min_chars_per_page: int = 40

    # --- Email ---
    # "console" logs emails (development); "smtp" sends via SMTP.
    email_backend: Literal["console", "smtp"] = "console"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = "FormPilot AI <no-reply@formpilot.ai>"

    # --- Google ---
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:3000/api/v1/integrations/google/callback"

    # --- Payments ---
    paystack_secret_key: str = ""
    paystack_public_key: str = ""
    paystack_base_url: str = "https://api.paystack.co"
    stripe_secret_key: str = ""

    # --- Admin bootstrap ---
    admin_emails: Annotated[list[str], NoDecode] = Field(default_factory=list)

    @field_validator("cors_origins", "admin_emails", mode="before")
    @classmethod
    def _split_csv(cls, v):
        if isinstance(v, str):
            v = v.strip()
            if v.startswith("["):
                import json

                return json.loads(v)
            return [s.strip() for s in v.split(",") if s.strip()]
        return v

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    def validate_for_production(self) -> list[str]:
        problems = []
        if self.secret_key.startswith("dev-"):
            problems.append("SECRET_KEY must be set to a strong random value")
        if not self.token_encryption_key:
            problems.append("TOKEN_ENCRYPTION_KEY must be set")
        if not self.cookie_secure:
            problems.append("COOKIE_SECURE must be true (HTTPS)")
        if self.database_url.startswith("sqlite"):
            problems.append("DATABASE_URL should point to PostgreSQL")
        return problems


@lru_cache
def get_settings() -> Settings:
    return Settings()
