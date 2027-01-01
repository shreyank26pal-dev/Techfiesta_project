"""All settings in one place (plan section 5 and 6). Values come from
environment variables or backend/.env, so nothing secret lives in git."""

import os
from dataclasses import dataclass, field
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _load_dotenv() -> None:
    """Tiny .env reader, so we don't need another package."""
    env = BACKEND_DIR / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv()


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class FlagLimits:
    too_light_share: float = 0.10
    too_heavy_share: float = 0.40
    too_heavy_min_cos: int = 3
    blooms_check_from_level: int = 4
    blooms_low_share: float = 0.80


@dataclass(frozen=True)
class Settings:
    # Database. Empty MONGO_URL = in-memory store (fine for demos and tests).
    mongo_url: str = field(default_factory=lambda: os.getenv("MONGO_URL", ""))
    mongo_db: str = field(default_factory=lambda: os.getenv("MONGO_DB", "acadiq"))

    # Step 2 local tagging models (plan section 6).
    co_embedding_model: str = field(
        default_factory=lambda: os.getenv("CO_EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
    )
    blooms_hf_model: str = field(
        default_factory=lambda: os.getenv("BLOOMS_HF_MODEL", "phoenix28/bloom-taxonomy-classifier")
    )
    # "hybrid" (benchmarked verbs-primary + phoenix28 fallback), "verbs", or "model"
    blooms_mode: str = field(default_factory=lambda: os.getenv("BLOOMS_MODE", "hybrid"))
    close_co_gap: float = field(default_factory=lambda: float(os.getenv("CLOSE_CO_GAP", "0.05")))
    training_copy_cutoff: float = field(
        default_factory=lambda: float(os.getenv("TRAINING_COPY_CUTOFF", "0.88"))
    )
    past_paper_repeat_cutoff: float = field(
        default_factory=lambda: float(os.getenv("PAST_PAPER_REPEAT_CUTOFF", "0.85"))
    )
    training_questions_path: Path = BACKEND_DIR.parent / "training" / "data" / "pict_tagged_questions.json"

    # Local models through Ollama.
    ollama_url: str = field(default_factory=lambda: os.getenv("OLLAMA_URL", "http://localhost:11434"))
    question_model: str = field(default_factory=lambda: os.getenv("QUESTION_MODEL", "qwen3.5:4b"))
    card_model: str = field(default_factory=lambda: os.getenv("CARD_MODEL", "qwen3.5:4b"))
    # Must match the system prompt used in training ("" = none).
    question_system_prompt: str = field(default_factory=lambda: os.getenv("QUESTION_SYSTEM_PROMPT", ""))
    llm_timeout_s: float = field(default_factory=lambda: float(os.getenv("LLM_TIMEOUT_S", "60")))
    diagram_timeout_s: float = field(
        default_factory=lambda: float(os.getenv("DIAGRAM_TIMEOUT_S", "150"))
    )
    local_llm_concurrency: int = field(
        default_factory=lambda: max(1, int(os.getenv("LOCAL_LLM_CONCURRENCY", "1")))
    )
    new_questions_per_request: int = field(default_factory=lambda: int(os.getenv("NEW_QUESTIONS", "3")))

    # Tier-A Scale Backend: OpenAI-compatible / vLLM / Groq / Together GPU serving.
    openai_compat_base_url: str = field(
        default_factory=lambda: os.getenv("OPENAI_COMPAT_BASE_URL", "").rstrip("/")
    )
    openai_compat_api_key: str = field(
        default_factory=lambda: os.getenv("OPENAI_COMPAT_API_KEY", "")
    )
    openai_compat_model: str = field(
        default_factory=lambda: os.getenv("OPENAI_COMPAT_MODEL", "")
    )

    # Tier-C Cloud Fallback: Gemini Flash.
    gemini_enabled: bool = field(default_factory=lambda: _bool("GEMINI_ENABLED", True))
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
    gemini_model: str = field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))

    cors_origins: list[str] = field(
        default_factory=lambda: os.getenv(
            "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
        ).split(",")
    )
    flags: FlagLimits = field(default_factory=FlagLimits)


settings = Settings()
