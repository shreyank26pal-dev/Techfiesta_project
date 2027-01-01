"""Application configuration settings for AcadIQ."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"
_BACKEND_ENV = Path(__file__).resolve().parents[2] / ".env"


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
    # NVIDIA System One CO analyzer (mirrors root analyze.py)
    nvidia_api_key: str = ""
    decision_api_url: str = "https://integrate.api.nvidia.com/v1/systemone"
    decision_model: str = "nvidia/nemotron-3.5-decision-8b"
    # Lite Nemotron chat model (4B) for CO drafting, with ultra-cheap fallback.
    nvidia_chat_url: str = "https://integrate.api.nvidia.com/v1/chat/completions"
    nvidia_chat_model: str = "nvidia/nemotron-3.5-bolt-e4b"
    nvidia_chat_fallback_model: str = "poolside/laguna-xs-2.1"
    nvidia_chat_timeout_s: float = 90.0
    decision_threshold: float = 0.5
    region_threshold: float = 0.5
    context_prompt: str = ""
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"

    model_config = SettingsConfigDict(
        env_file=(str(_REPO_ROOT_ENV), str(_BACKEND_ENV)),
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
