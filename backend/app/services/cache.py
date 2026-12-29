"""T1 Saved AI Answers Cache & Rupee Cost Meter (plan sections 4, 8, 10, 12)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

# Plan section 8 reference pricing: $1.50/M input, $7.50/M output @ ₹90/$
USD_TO_INR = 90.0
GEMINI_INPUT_USD_PER_M = 1.50
GEMINI_OUTPUT_USD_PER_M = 7.50


@dataclass
class UsageMeter:
    qwen_calls: int = 0
    gemini_calls: int = 0
    fallback_triggers: int = 0
    cache_hits: int = 0
    gemini_input_tokens: int = 0
    gemini_output_tokens: int = 0
    per_paper_inr: dict[str, float] = field(default_factory=dict)

    @property
    def total_gemini_cost_inr(self) -> float:
        usd = (
            (self.gemini_input_tokens / 1_000_000.0) * GEMINI_INPUT_USD_PER_M
            + (self.gemini_output_tokens / 1_000_000.0) * GEMINI_OUTPUT_USD_PER_M
        )
        return round(usd * USD_TO_INR, 4)

    def record_gemini_usage(
        self, input_tokens: int, output_tokens: int, paper_id: str | None = None
    ) -> float:
        self.gemini_calls += 1
        self.gemini_input_tokens += max(0, input_tokens)
        self.gemini_output_tokens += max(0, output_tokens)
        call_usd = (
            (max(0, input_tokens) / 1_000_000.0) * GEMINI_INPUT_USD_PER_M
            + (max(0, output_tokens) / 1_000_000.0) * GEMINI_OUTPUT_USD_PER_M
        )
        call_inr = round(call_usd * USD_TO_INR, 4)
        if paper_id:
            self.per_paper_inr[paper_id] = round(
                self.per_paper_inr.get(paper_id, 0.0) + call_inr, 4
            )
        return call_inr

    def summary(self) -> dict[str, Any]:
        total_requests = self.qwen_calls + self.gemini_calls
        fallback_share = (
            round(self.fallback_triggers / max(1, total_requests), 4)
            if total_requests
            else 0.0
        )
        return {
            "qwen_calls": self.qwen_calls,
            "gemini_calls": self.gemini_calls,
            "fallback_triggers": self.fallback_triggers,
            "gemini_fallback_share": fallback_share,
            "cache_hits": self.cache_hits,
            "gemini_input_tokens": self.gemini_input_tokens,
            "gemini_output_tokens": self.gemini_output_tokens,
            "total_gemini_cost_inr": self.total_gemini_cost_inr,
            "per_paper_inr": dict(self.per_paper_inr),
        }


class AnswerCache:
    """Request-hash cache for Step 5 options (skipped on Regenerate)."""

    PROMPT_VERSION = "f2-qwen35-v1"

    def __init__(self) -> None:
        self._mem: dict[str, dict[str, Any]] = {}
        self.meter = UsageMeter()

    @classmethod
    def make_key(cls, payload: dict[str, Any]) -> str:
        canonical = json.dumps(payload, sort_keys=True, ensure_ascii=True)
        return hashlib.sha256(f"{cls.PROMPT_VERSION}:{canonical}".encode("utf-8")).hexdigest()

    def get(self, key: str) -> list[dict[str, Any]] | None:
        hit = self._mem.get(key)
        if hit is not None:
            self.meter.cache_hits += 1
            return hit["options"]
        return None

    def set(self, key: str, options: list[dict[str, Any]]) -> None:
        self._mem[key] = {
            "options": options,
            "saved_at": datetime.now(timezone.utc).isoformat(),
        }

    def clear(self) -> None:
        self._mem.clear()


ai_cache = AnswerCache()
