"""Multi-tier resilient LLM router:
1. Tier A (Large-Scale GPU / Cloud): OpenAI-compatible `/v1/chat/completions`
   (vLLM continuous batching cluster, Groq, Together, OpenRouter, or OpenAI)
   when `OPENAI_COMPAT_BASE_URL` is configured — full parallel concurrency.
2. Tier B (Any Local Device): Ollama (`OLLAMA_URL`) guarded by a priority-aware
   concurrency gate (`LOCAL_LLM_CONCURRENCY`, default 1 on CPU laptops) so queued
   background cards never starve interactive diagram/question requests or eat
   into their HTTP read timeout, with fast 3.5s connect failover when offline.
3. Tier C (Serverless / Burst Overflow): Google Gemini Flash (`GEMINI_API_KEY`)
   with automatic model-alias fallback to `gemini-2.5-flash`.
"""

from __future__ import annotations

import asyncio
import heapq
import json
import re
from contextlib import asynccontextmanager
from typing import Any, Optional

import httpx

from app.core.settings import settings
from app.services.cache import ai_cache


class LLMError(Exception):
    """Any failure we should answer with a retry or the fallback."""


class _PriorityGate:
    """Bounds concurrent local CPU/GPU Ollama calls and lets interactive requests
    (priority 0: diagrams, question generation, assistant) jump ahead of
    background justification-card calls (priority 1).
    """

    def __init__(self, limit: int) -> None:
        self._limit = max(1, limit)
        self._active = 0
        self._seq = 0
        self._waiters: list[tuple[int, int, asyncio.Future[None]]] = []

    @asynccontextmanager
    async def acquire(self, priority: int = 0):
        if self._active < self._limit and not self._waiters:
            self._active += 1
        else:
            loop = asyncio.get_running_loop()
            fut: asyncio.Future[None] = loop.create_future()
            self._seq += 1
            heapq.heappush(self._waiters, (priority, self._seq, fut))
            try:
                await fut
            except asyncio.CancelledError:
                if fut.done() and not fut.cancelled():
                    self._release()
                raise
        try:
            yield
        finally:
            self._release()

    def _release(self) -> None:
        while self._waiters:
            _, _, fut = heapq.heappop(self._waiters)
            if not fut.done():
                fut.set_result(None)
                return
        self._active = max(0, self._active - 1)


_gates_by_loop: dict[int, _PriorityGate] = {}


def _get_local_gate() -> _PriorityGate:
    loop_id = id(asyncio.get_running_loop())
    gate = _gates_by_loop.get(loop_id)
    if gate is None:
        gate = _PriorityGate(settings.local_llm_concurrency)
        _gates_by_loop[loop_id] = gate
    return gate


def _strip_think(raw: str) -> str:
    return re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()


def openai_compat_available() -> bool:
    return bool(settings.openai_compat_base_url)


async def _openai_compat_chat(
    model: str,
    messages: list[dict[str, str]],
    *,
    json_schema: Optional[dict[str, Any]] = None,
    temperature: float = 0.7,
    max_tokens: int = 280,
    read_timeout: float = 60.0,
) -> str:
    """High-throughput batched GPU / cloud serving (vLLM, Groq, Together, OpenAI)."""
    target_model = settings.openai_compat_model or model
    headers = {"Content-Type": "application/json"}
    if settings.openai_compat_api_key:
        headers["Authorization"] = f"Bearer {settings.openai_compat_api_key}"

    msgs = list(messages)
    body: dict[str, Any] = {
        "model": target_model,
        "messages": msgs,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_schema is not None:
        body["response_format"] = {"type": "json_object"}
        schema_hint = json.dumps(json_schema, separators=(",", ":"))
        if msgs and msgs[-1].get("role") == "user":
            msgs[-1] = {
                **msgs[-1],
                "content": f"{msgs[-1]['content']}\n\nJSON Schema:\n{schema_hint}",
            }

    timeout = httpx.Timeout(read_timeout, connect=5.0)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            res = await client.post(
                f"{settings.openai_compat_base_url}/chat/completions",
                headers=headers,
                json=body,
            )
    except httpx.HTTPError as exc:
        raise LLMError(f"Scale LLM endpoint not reachable or timed out: {exc!r}") from exc
    if res.status_code != 200:
        raise LLMError(f"Scale LLM endpoint answered {res.status_code}: {res.text[:200]}")
    ai_cache.meter.qwen_calls += 1
    choices = res.json().get("choices") or []
    content = (choices[0].get("message", {}).get("content", "") if choices else "") or ""
    return _strip_think(content)


async def ollama_chat(
    model: str,
    messages: list[dict[str, str]],
    *,
    json_schema: Optional[dict[str, Any]] = None,
    temperature: float = 0.7,
    max_tokens: int = 280,
) -> str:
    # Larger structured diagram calls get the extended diagram timeout; background
    # justification cards (json_schema != None and max_tokens <= 300) run at lower priority.
    is_heavy_diagram = json_schema is not None and max_tokens > 300
    is_background_card = json_schema is not None and max_tokens <= 300
    read_timeout = (
        max(settings.llm_timeout_s, settings.diagram_timeout_s)
        if is_heavy_diagram
        else settings.llm_timeout_s
    )

    # Tier A: If a batched GPU / OpenAI-compatible cluster (vLLM / Groq / etc.) is
    # configured, run concurrently with zero single-CPU queueing.
    if openai_compat_available():
        try:
            return await _openai_compat_chat(
                model,
                messages,
                json_schema=json_schema,
                temperature=temperature,
                max_tokens=max_tokens,
                read_timeout=read_timeout,
            )
        except LLMError:
            if not await ollama_up():
                raise

    # Tier B: Local Ollama — acquire priority gate BEFORE starting the HTTP timeout clock.
    priority = 1 if is_background_card else 0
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

    timeout = httpx.Timeout(read_timeout, connect=3.5)
    async with _get_local_gate().acquire(priority=priority):
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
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
    if openai_compat_available():
        return True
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
        models_to_try = [settings.gemini_model]
        if "gemini-2.5-flash" not in models_to_try:
            models_to_try.append("gemini-2.5-flash")

        last_exc: Exception | None = None
        res = None
        for model_name in models_to_try:
            try:
                res = await client.aio.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=schema,
                        temperature=0.5,
                        thinking_config=types.ThinkingConfig(thinking_budget=0),
                    ),
                )
                break
            except Exception as exc:
                last_exc = exc
                if "404" in str(exc) or "NOT_FOUND" in str(exc).upper():
                    continue
                raise
        if res is None:
            raise last_exc or RuntimeError("No Gemini model succeeded")

        usage = getattr(res, "usage_metadata", None)
        in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
        out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
        ai_cache.meter.record_gemini_usage(in_tok, out_tok, paper_id=paper_id)
        return schema.model_validate(json.loads(res.text))
    except Exception as exc:  # network, quota, bad JSON: all mean "failed"
        raise LLMError(f"Gemini failed: {exc!r}") from exc
