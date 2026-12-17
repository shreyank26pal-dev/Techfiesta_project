"""Unified structured-output LLM client with hash caching and deterministic fallback."""

import hashlib
import json
from pathlib import Path
from typing import TypeVar
import httpx
from pydantic import BaseModel

from app.core.config import get_settings

T = TypeVar("T", bound=BaseModel)

_CACHE_DIR = Path(__file__).resolve().parents[2] / ".llm_cache"


class LLMClient:
    """Wrapper over Gemini structured JSON outputs with deterministic offline cache."""

    def __init__(self) -> None:
        self.settings = get_settings()
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)

    def _cache_path(self, cache_key: str, prompt: str) -> Path:
        digest = hashlib.sha256(f"{cache_key}:{prompt}".encode("utf-8")).hexdigest()[:24]
        return _CACHE_DIR / f"{digest}.json"

    def generate_structured(
        self,
        prompt: str,
        response_schema: type[T],
        cache_key: str,
        fallback_payload: dict | None = None,
    ) -> T:
        """Return a validated Pydantic model from cache, Gemini API, or safe fallback."""
        cache_file = self._cache_path(cache_key, prompt)
        if self.settings.demo_cache_mode and cache_file.exists():
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            return response_schema.model_validate(data)

        if self.settings.gemini_api_key:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{self.settings.gemini_model}:generateContent?key={self.settings.gemini_api_key}"
            )
            body = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "temperature": 0.2,
                },
            }
            try:
                resp = httpx.post(url, json=body, timeout=20.0)
                resp.raise_for_status()
                text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                parsed = json.loads(text)
                validated = response_schema.model_validate(parsed)
                cache_file.write_text(validated.model_dump_json(indent=2), encoding="utf-8")
                return validated
            except Exception:
                pass

        if fallback_payload is not None:
            return response_schema.model_validate(fallback_payload)

        raise RuntimeError(f"LLM unavailable and no fallback provided for cache_key={cache_key}")


llm_client = LLMClient()
