"""Application configuration settings for AcadIQ."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or defaults."""

    app_name: str = "AcadIQ Academic Intelligence Platform"
    api_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./acadiq_dev.db"
    supabase_jwt_secret: str = ""
    # Dual-model LLM routing (aligned with Team 2):
    # - Text-only tasks -> local Qwen via Ollama first, Gemini fallback
    # - Diagram / image / visual tasks -> Gemini multimodal directly
    ollama_enabled: bool = True
    ollama_url: str = "http://127.0.0.1:11434"
    qwen_model: str = "qwen3.5:4b"
    gemini_enabled: bool = True
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    llm_timeout_s: float = 25.0
    demo_cache_mode: bool = True
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
