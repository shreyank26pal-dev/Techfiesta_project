"""Repeat & Training-Copy Guard (plan sections 4, 5, 7 & T1).

Reuses the in-memory `BAAI/bge-small-en-v1.5` embedder from `tagger.py` for semantic
cosine similarity, falling back cleanly to character `SequenceMatcher` when running
in lightweight lexical mode (`TAGGER=lexical`).
"""

from __future__ import annotations

import difflib
import json
import re
from pathlib import Path
from typing import Any

from app.core.settings import settings
from app.ml.tagger import embed_texts, max_semantic_similarity


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()


def lexical_similarity(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, _norm(a), _norm(b)).ratio()


def best_similarity(query: str, candidates: list[str]) -> tuple[float, int]:
    """Return `(best_score, index)` across `candidates` (`0.0, -1` if empty)."""
    valid = [c for c in candidates if c and c.strip()]
    if not valid:
        return 0.0, -1
    sem = max_semantic_similarity(query, valid)
    if sem is not None:
        return sem
    scores = [lexical_similarity(query, c) for c in valid]
    best_i = max(range(len(scores)), key=lambda i: scores[i])
    return scores[best_i], best_i


class TrainingCopyGuard:
    """Drops newly generated questions that near-copy a fine-tuning training question."""

    def __init__(self) -> None:
        self._loaded = False
        self._texts: list[str] = []
        self._vecs: Any = None

    def _ensure_loaded(self, path: Path | None = None) -> None:
        if self._loaded:
            return
        self._loaded = True
        p = path or settings.training_questions_path
        if not p.exists():
            return
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            self._texts = [q["text"] for q in raw.get("questions", []) if q.get("text")]
            self._vecs = embed_texts(self._texts)
        except Exception:
            self._texts = []
            self._vecs = None

    def is_near_copy(self, text: str, cutoff: float | None = None) -> bool:
        self._ensure_loaded()
        if not self._texts:
            return False
        limit = settings.training_copy_cutoff if cutoff is None else cutoff
        if self._vecs is not None:
            q_vecs = embed_texts([text])
            if q_vecs is not None:
                best = max(float(q_vecs[0] @ v) for v in self._vecs)
                return best >= limit
        return any(lexical_similarity(text, t) >= limit for t in self._texts)


training_copy_guard = TrainingCopyGuard()


def find_past_paper_repeat(
    text: str,
    past_paper_items: list[dict[str, Any]],
    cutoff: float | None = None,
) -> str | None:
    """T1 Repeat Check: returns a human-readable warning string if `>= cutoff` (default 0.85)."""
    valid = [p for p in past_paper_items if p.get("text")]
    if not valid:
        return None
    limit = settings.past_paper_repeat_cutoff if cutoff is None else cutoff
    score, idx = best_similarity(text, [p["text"] for p in valid])
    if score >= limit and idx >= 0:
        hit = valid[idx]
        yr = f" ({hit['year']})" if hit.get("year") else ""
        snippet = hit["text"][:75].rstrip() + ("..." if len(hit["text"]) > 75 else "")
        return f"Similar ({int(round(score * 100))}%) to past paper{yr}: {snippet}"
    return None
