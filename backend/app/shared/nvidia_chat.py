"""NVIDIA Integrate chat-completions client (lite Nemotron with cheap fallback).

Uses the OpenAI-compatible NVIDIA endpoint:
    https://integrate.api.nvidia.com/v1/chat/completions
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any

import requests

from app.core.config import get_settings

_CACHE_DIR = Path(__file__).resolve().parents[2] / ".llm_cache"
_FAILED_MODELS: dict[str, float] = {}
_FAILURE_COOLDOWN_S = 120.0


def _extract_json(raw: str) -> Any | None:
    text = re.sub(r"<think>.*?</think>", "", raw or "", flags=re.DOTALL).strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.DOTALL).strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Find the first balanced JSON object/array embedded in prose.
    for opener, closer in (("{", "}"), ("[", "]")):
        start = text.find(opener)
        if start == -1:
            continue
        depth = 0
        in_string = False
        escaped = False
        for idx in range(start, len(text)):
            ch = text[idx]
            if in_string:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_string = False
                continue
            if ch == '"':
                in_string = True
            elif ch == opener:
                depth += 1
            elif ch == closer:
                depth -= 1
                if depth == 0:
                    candidate = text[start : idx + 1]
                    try:
                        return json.loads(candidate)
                    except json.JSONDecodeError:
                        break
    return None


def _model_chain() -> list[str]:
    settings = get_settings()
    models = [settings.nvidia_chat_model, settings.nvidia_chat_fallback_model]
    seen: list[str] = []
    for model in models:
        name = (model or "").strip()
        if name and name not in seen:
            seen.append(name)
    return seen


def _cache_file(prompt: str, models: list[str]) -> Path:
    digest = hashlib.sha256(
        f"{'|'.join(models)}::{prompt}".encode("utf-8")
    ).hexdigest()[:24]
    return _CACHE_DIR / f"nvidia_chat_{digest}.json"


def chat_json(
    prompt: str,
    *,
    max_tokens: int = 2400,
    temperature: float = 0.35,
    timeout_s: float | None = None,
) -> tuple[Any | None, str | None]:
    """Return (parsed JSON, model_used) from the first working NVIDIA chat model."""
    settings = get_settings()
    api_key = (settings.nvidia_api_key or "").strip()
    if not api_key:
        return None, None

    models = _model_chain()
    if not models:
        return None, None

    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = _cache_file(prompt, models)
    if settings.demo_cache_mode and cache_path.exists():
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            return cached.get("data"), cached.get("model")
        except (OSError, json.JSONDecodeError):
            pass

    now = time.time()
    url = settings.nvidia_chat_url
    request_timeout = timeout_s or settings.nvidia_chat_timeout_s

    for model in models:
        skip_until = _FAILED_MODELS.get(model, 0.0)
        if skip_until > now:
            continue
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "top_p": 0.95,
            "max_tokens": max_tokens,
            "stream": True,
        }
        if model.startswith("nvidia/nemotron") or "inkling" in model:
            payload["chat_template_kwargs"] = {"enable_thinking": True}
        model_timeout = request_timeout
        if model == settings.nvidia_chat_model and len(models) > 1:
            # Keep the primary lite model on a short leash before falling back.
            model_timeout = min(request_timeout, 6.0)
        try:
            content = _stream_completion(
                url=url,
                api_key=api_key,
                payload=payload,
                connect_timeout=5.0,
                read_timeout=model_timeout,
                total_timeout=max(request_timeout, model_timeout),
            )
            parsed = _extract_json(content)
            if parsed is None:
                raise ValueError("Model did not return valid JSON.")
            if settings.demo_cache_mode:
                try:
                    cache_path.write_text(
                        json.dumps({"data": parsed, "model": model}, indent=2),
                        encoding="utf-8",
                    )
                except OSError:
                    pass
            return parsed, model
        except Exception:
            _FAILED_MODELS[model] = time.time() + _FAILURE_COOLDOWN_S
            continue
    return None, None


def _stream_completion(
    *,
    url: str,
    api_key: str,
    payload: dict[str, Any],
    connect_timeout: float,
    read_timeout: float,
    total_timeout: float,
) -> str:
    """Consume an OpenAI-compatible SSE chat completion stream.

    Streaming matters for reasoning models: waiting for a non-streamed
    response can exceed the read timeout even when tokens are arriving.
    """
    started = time.time()
    content_parts: list[str] = []
    with requests.post(
        url,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        },
        json=payload,
        timeout=(connect_timeout, read_timeout),
        stream=True,
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if time.time() - started > total_timeout:
                raise TimeoutError("Streaming completion exceeded total timeout.")
            if not line:
                continue
            text = line.decode("utf-8", errors="ignore").strip()
            if not text.startswith("data:"):
                continue
            data = text[5:].strip()
            if data == "[DONE]":
                break
            try:
                event = json.loads(data)
            except json.JSONDecodeError:
                continue
            choices = event.get("choices") or []
            if not choices:
                continue
            choice = choices[0] or {}
            delta = choice.get("delta") or {}
            piece = delta.get("content")
            if piece:
                content_parts.append(piece)
            if choice.get("finish_reason"):
                break
    # Only the final assistant content is valid output; reasoning traces must
    # never be parsed as the response JSON.
    return "".join(content_parts)
