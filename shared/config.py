"""
Centralised application settings loaded from environment variables / .env file.
"""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Anthropic
    anthropic_api_key: str = ""

    # Google Gemini
    gemini_api_key: str = ""

    # Groq
    groq_api_key: str = ""

    # Plaid
    plaid_client_id: str = ""
    plaid_secret: str = ""
    plaid_env: str = "sandbox"

    # Google / Gmail
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/auth/google/callback"

    # Database
    database_url: str = "postgresql+asyncpg://admin:secret@localhost:5432/subscriptions"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Firebase
    firebase_credentials_path: str = "./firebase-service-account.json"

    # App
    secret_key: str = "change-me-in-production"
    debug: bool = True

    # LLM model
    claude_model: str = "claude-sonnet-4-6"


@lru_cache
def get_settings() -> Settings:
    return Settings()
