"""Thin clients for the two LLM back ends: Ollama (main) and Gemini (fallback)."""

from __future__ import annotations

import json
import re
from typing import Any, Optional

import httpx

from app.core.settings import settings
from app.services.cache import ai_cache


class LLMError(Exception):
    """Any failure we should answer with a retry or the fallback."""


def _strip_think(raw: str) -> str:
    return re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()


async def ollama_chat(
    model: str,
    messages: list[dict[str, str]],
    *,
    json_schema: Optional[dict[str, Any]] = None,
    temperature: float = 0.7,
    max_tokens: int = 280,
) -> str:
    body: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": False,
        "think": False,  # Qwen 3.5 thinks by default, which is slow on CPU (plan section 6)
        "options": {
            "temperature": temperature,
            "num_predict": max_tokens,
            # Official Qwen 3.5 anti-repetition settings (prevents token loop artifacts)
            "presence_penalty": 1.5,
            "repeat_penalty": 1.1,
        },
    }
    if json_schema is not None:
        body["format"] = json_schema
    try:
        async with httpx.AsyncClient(timeout=settings.llm_timeout_s) as client:
            res = await client.post(f"{settings.ollama_url}/api/chat", json=body)
            if res.status_code == 400 and "think" in res.text:
                body.pop("think")  # models without a thinking mode reject the flag
                res = await client.post(f"{settings.ollama_url}/api/chat", json=body)
    except (httpx.ConnectError, httpx.TimeoutException) as exc:
        raise LLMError(f"Ollama not reachable or too slow: {exc!r}") from exc
    if res.status_code != 200:
        raise LLMError(f"Ollama answered {res.status_code}: {res.text[:200]}")
    ai_cache.meter.qwen_calls += 1
    return _strip_think(res.json().get("message", {}).get("content", ""))


async def ollama_up() -> bool:
    try:
        async with httpx.AsyncClient(timeout=2) as client:
            return (await client.get(f"{settings.ollama_url}/api/tags")).status_code == 200
    except httpx.HTTPError:
        return False


def gemini_available() -> bool:
    return settings.gemini_enabled and bool(settings.gemini_api_key)


async def gemini_json(prompt: str, schema: type, paper_id: str | None = None) -> Any:
    """One Gemini call that must return JSON matching a Pydantic model."""
    if not gemini_available():
        raise LLMError("Gemini fallback is turned off or has no API key.")
    try:
        from google import genai
        from google.genai import types

        timeout_ms = int(max(30.0, settings.llm_timeout_s) * 1000)
        client = genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )
        res = await client.aio.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=schema,
                temperature=0.5,
                # Disable hidden thinking budget on gemini-3.8-flash to avoid 504 DEADLINE_EXCEEDED
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            ),
        )
        usage = getattr(res, "usage_metadata", None)
        in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
        out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
        ai_cache.meter.record_gemini_usage(in_tok, out_tok, paper_id=paper_id)
        return schema.model_validate(json.loads(res.text))
    except Exception as exc:  # network, quota, bad JSON: all mean "failed"
        raise LLMError(f"Gemini failed: {exc!r}") from exc
