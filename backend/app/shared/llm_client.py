"""Simultaneous dual-model structured LLM router: local Qwen (text) + Gemini (diagrams/multimodal/fallback)."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Literal, TypeVar
import httpx
from pydantic import BaseModel

from app.core.config import get_settings

T = TypeVar("T", bound=BaseModel)

_CACHE_DIR = Path(__file__).resolve().parents[2] / ".llm_cache"


@dataclass
class LLMRoutingInfo:
    """Telemetry describing which model handled a request and why."""

    model_used: str
    modality: Literal["text", "diagram_or_image"]
    routing_reason: str


def _strip_think_and_fences(raw: str) -> str:
    """Remove Qwen <think> blocks and markdown code fences before JSON validation."""
    cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL).strip()
    return cleaned


class LLMClient:
    """Dual-model wrapper routing text tasks to local Qwen and visual/diagram tasks to Gemini."""

    def __init__(self) -> None:
        self.settings = get_settings()
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        self.last_routing: LLMRoutingInfo | None = None

    def _cache_path(self, cache_key: str, prompt: str, modality: str) -> Path:
        digest = hashlib.sha256(f"{cache_key}:{modality}:{prompt}".encode("utf-8")).hexdigest()[:24]
        return _CACHE_DIR / f"{digest}.json"

    def _call_ollama_qwen(self, prompt: str, response_schema: type[T]) -> T | None:
        """Query local Ollama Qwen with JSON schema output and fast local-refused failure."""
        if not self.settings.ollama_enabled or not self.settings.ollama_url:
            return None

        url = f"{self.settings.ollama_url.rstrip('/')}/api/chat"
        body: dict[str, Any] = {
            "model": self.settings.qwen_model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "think": False,
            "format": response_schema.model_json_schema(),
            "options": {
                "temperature": 0.2,
                "presence_penalty": 1.5,
                "repeat_penalty": 1.1,
            },
        }
        try:
            resp = httpx.post(url, json=body, timeout=self.settings.llm_timeout_s)
            if resp.status_code == 400 and "think" in resp.text:
                body.pop("think", None)
                resp = httpx.post(url, json=body, timeout=self.settings.llm_timeout_s)
            resp.raise_for_status()
            raw_text = resp.json().get("message", {}).get("content", "")
            parsed = json.loads(_strip_think_and_fences(raw_text))
            return response_schema.model_validate(parsed)
        except Exception:
            return None

    def _call_gemini(
        self,
        prompt: str,
        response_schema: type[T],
        images_b64: list[dict[str, str]] | None = None,
    ) -> T | None:
        """Query Gemini REST API supporting both text and inline PNG diagram/image parts."""
        if not self.settings.gemini_enabled or not self.settings.gemini_api_key:
            return None

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent?key={self.settings.gemini_api_key}"
        )
        parts: list[dict[str, Any]] = [{"text": prompt}]
        for img in (images_b64 or [])[:4]:
            b64_data = img.get("data_b64", "")
            if b64_data:
                parts.append(
                    {
                        "inline_data": {
                            "mime_type": img.get("mime_type", "image/png"),
                            "data": b64_data,
                        }
                    }
                )

        body = {
            "contents": [{"parts": parts}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.2,
            },
        }
        try:
            resp = httpx.post(url, json=body, timeout=self.settings.llm_timeout_s)
            resp.raise_for_status()
            text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(_strip_think_and_fences(text))
            return response_schema.model_validate(parsed)
        except Exception:
            return None

    def generate_structured_with_meta(
        self,
        prompt: str,
        response_schema: type[T],
        cache_key: str,
        fallback_payload: dict | None = None,
        *,
        has_images_or_diagrams: bool = False,
        images_b64: list[dict[str, str]] | None = None,
        prefer_model: Literal["auto", "qwen", "gemini"] = "auto",
    ) -> tuple[T, LLMRoutingInfo]:
        """Route text workloads to local Qwen and image/diagram workloads to Gemini."""
        is_visual = has_images_or_diagrams or bool(images_b64)
        modality: Literal["text", "diagram_or_image"] = "diagram_or_image" if is_visual else "text"

        cache_file = self._cache_path(cache_key, prompt, modality)
        if self.settings.demo_cache_mode and cache_file.exists():
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            cached_model = data.pop("_cached_model", None) if isinstance(data, dict) else None
            validated = response_schema.model_validate(data)
            info = LLMRoutingInfo(
                model_used=cached_model or (self.settings.gemini_model if is_visual else self.settings.qwen_model),
                modality=modality,
                routing_reason=f"Served from deterministic cache ({modality}).",
            )
            self.last_routing = info
            return validated, info

        def _save_cache(model_obj: T, model_name: str) -> None:
            payload = model_obj.model_dump()
            payload["_cached_model"] = model_name
            cache_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

        # Visual / diagram / image path -> Gemini multimodal directly
        if is_visual or prefer_model == "gemini":
            res = self._call_gemini(prompt, response_schema, images_b64=images_b64)
            if res is not None:
                _save_cache(res, self.settings.gemini_model)
                info = LLMRoutingInfo(
                    model_used=self.settings.gemini_model,
                    modality=modality,
                    routing_reason=(
                        "Detected diagrams/images in input; routed to Gemini multimodal."
                        if is_visual
                        else "Explicitly requested Gemini."
                    ),
                )
                self.last_routing = info
                return res, info

        # Text-only path -> local Qwen via Ollama first, Gemini fallback if Ollama unavailable
        if not is_visual and prefer_model in ("auto", "qwen"):
            qwen_res = self._call_ollama_qwen(prompt, response_schema)
            if qwen_res is not None:
                _save_cache(qwen_res, self.settings.qwen_model)
                info = LLMRoutingInfo(
                    model_used=self.settings.qwen_model,
                    modality="text",
                    routing_reason="Text-only workload routed to local Qwen (Ollama).",
                )
                self.last_routing = info
                return qwen_res, info

            if prefer_model == "auto":
                gem_res = self._call_gemini(prompt, response_schema)
                if gem_res is not None:
                    _save_cache(gem_res, self.settings.gemini_model)
                    info = LLMRoutingInfo(
                        model_used=self.settings.gemini_model,
                        modality="text",
                        routing_reason="Ollama Qwen unavailable; fell back to Gemini for text workload.",
                    )
                    self.last_routing = info
                    return gem_res, info

        if fallback_payload is not None:
            validated = response_schema.model_validate(fallback_payload)
            info = LLMRoutingInfo(
                model_used="deterministic-fallback",
                modality=modality,
                routing_reason=(
                    "Diagram/image input detected (would use Gemini multimodal with GEMINI_API_KEY); used offline fallback."
                    if is_visual
                    else "Text-only workload (would use Qwen/Gemini when running); used offline fallback."
                ),
            )
            self.last_routing = info
            return validated, info

        raise RuntimeError(f"LLM unavailable and no fallback provided for cache_key={cache_key}")

    def generate_structured(
        self,
        prompt: str,
        response_schema: type[T],
        cache_key: str,
        fallback_payload: dict | None = None,
        *,
        has_images_or_diagrams: bool = False,
        images_b64: list[dict[str, str]] | None = None,
        prefer_model: Literal["auto", "qwen", "gemini"] = "auto",
    ) -> T:
        """Backward-compatible wrapper returning only the validated Pydantic model."""
        res, _ = self.generate_structured_with_meta(
            prompt=prompt,
            response_schema=response_schema,
            cache_key=cache_key,
            fallback_payload=fallback_payload,
            has_images_or_diagrams=has_images_or_diagrams,
            images_b64=images_b64,
            prefer_model=prefer_model,
        )
        return res


llm_client = LLMClient()
