"""Thin clients for the two LLM back ends: Ollama (main) and Gemini (fallback)."""

from __future__ import annotations

import json
from typing import Any, Optional

import httpx

from app.core.settings import settings


class LLMError(Exception):
    """Any failure we should answer with a retry or the fallback."""


async def ollama_chat(
    model: str,
    messages: list[dict[str, str]],
    *,
    json_schema: Optional[dict[str, Any]] = None,
    temperature: float = 0.7,
    max_tokens: int = 400,
) -> str:
    body: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": False,
        "think": False,  # Qwen 3.5 thinks by default, which is slow (plan section 6)
        "options": {"temperature": temperature, "num_predict": max_tokens},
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
    return res.json().get("message", {}).get("content", "").strip()


async def ollama_up() -> bool:
    try:
        async with httpx.AsyncClient(timeout=2) as client:
            return (await client.get(f"{settings.ollama_url}/api/tags")).status_code == 200
    except httpx.HTTPError:
        return False


def gemini_available() -> bool:
    return settings.gemini_enabled and bool(settings.gemini_api_key)


async def gemini_json(prompt: str, schema: type) -> Any:
    """One Gemini call that must return JSON matching a Pydantic model."""
    if not gemini_available():
        raise LLMError("Gemini fallback is turned off or has no API key.")
    try:
        from google import genai

        client = genai.Client(api_key=settings.gemini_api_key)
        res = await client.aio.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config={"response_mime_type": "application/json", "response_schema": schema},
        )
        return schema.model_validate(json.loads(res.text))
    except Exception as exc:  # network, quota, bad JSON: all mean "failed"
        raise LLMError(f"Gemini failed: {exc!r}") from exc
