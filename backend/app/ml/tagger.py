"""Step 2 tag suggestions: closest CO and a Bloom's level.

The teacher always confirms; these are only first guesses.

- CO: if `sentence-transformers` is installed, BAAI/bge-small-en-v1.5
  embeddings (plan section 6). Otherwise a word-overlap score against each
  CO's statement and topics, so the app works with no model download.
- Bloom's: the verb list from the plan (the backup in section 6). Swap in
  the phoenix28 classifier later once it is tested on 30 hand-tagged
  questions.
"""

from __future__ import annotations

import math
import os
import re
from functools import lru_cache
from typing import Any

CLOSE = 0.05  # two COs within this score are both suggested

# Longest phrases first so "differentiate between" beats "differentiate".
BLOOM_VERBS: dict[int, list[str]] = {
    6: ["design", "develop", "construct", "create", "formulate", "propose", "devise",
        "plan", "compose", "invent", "build", "write a program", "write an algorithm"],
    5: ["evaluate", "justify", "assess", "critique", "judge", "defend", "recommend",
        "argue", "appraise", "which is better", "comment on"],
    4: ["analyze", "analyse", "compare", "contrast", "differentiate", "distinguish",
        "examine", "investigate", "determine whether", "categorize", "deduce", "why"],
    3: ["apply", "compute", "calculate", "solve", "find", "demonstrate", "illustrate",
        "implement", "use", "show", "draw", "construct a", "write a query", "write sql",
        "count", "simulate", "trace", "for the given", "estimate"],
    2: ["explain", "describe", "discuss", "summarize", "interpret", "classify",
        "give an example", "with example", "how", "what is the role", "outline", "elaborate"],
    1: ["define", "list", "state", "name", "what is", "what are", "recall", "identify",
        "enumerate", "mention", "write short note", "label"],
}

_STOP = set("""a an the and or of to in on for with by is are be as at from this that
these those it its into using use given following any two three one each your what
which how why explain describe write""".split())


def suggest_blooms(text: str) -> int:
    """Highest level whose verb appears in the first clause-ish part of the question."""
    t = " " + re.sub(r"\s+", " ", text.lower()) + " "
    found = []
    for level, verbs in BLOOM_VERBS.items():
        for verb in verbs:
            m = re.search(r"(?<![a-z])" + re.escape(verb) + r"(?![a-z])", t)
            if m:
                found.append((m.start(), level))
                break
    if not found:
        return 2
    # Exam questions usually lead with the main verb, but a higher-order
    # verb (Analyze and up) anywhere in the question raises the level.
    first_level = min(found)[1]
    top = max(level for _, level in found)
    return max(first_level, top) if top >= 4 else first_level


def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    out = []
    for w in words:
        if w in _STOP or len(w) < 2:
            continue
        for suf in ("ing", "ies", "es", "ed", "s"):
            if len(w) > 4 and w.endswith(suf):
                w = w[: -len(suf)]
                break
        out.append(w)
    return out


def _lexical_scores(text: str, outcomes: list[dict[str, Any]]) -> list[float]:
    docs = [_tokens(o["statement"] + " " + " ".join(o["topics"]) * 2) for o in outcomes]
    n = len(docs)
    df: dict[str, int] = {}
    for d in docs:
        for w in set(d):
            df[w] = df.get(w, 0) + 1
    q = set(_tokens(text))
    scores = []
    for d in docs:
        ds = set(d)
        hit = sum(math.log(1 + n / df[w]) for w in q & ds)
        norm = math.sqrt(len(ds) or 1)
        scores.append(hit / norm)
    best = max(scores) or 1.0
    return [s / best for s in scores]  # 0..1, best = 1


@lru_cache(maxsize=1)
def _embedder():
    if os.getenv("TAGGER", "auto") == "lexical":
        return None
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore
    except ImportError:
        return None
    return SentenceTransformer("BAAI/bge-small-en-v1.5")


def _embedding_scores(text: str, outcomes: list[dict[str, Any]]):
    model = _embedder()
    if model is None:
        return None
    co_texts = [o["statement"] + " Topics: " + ", ".join(o["topics"]) for o in outcomes]
    vecs = model.encode([text] + co_texts, normalize_embeddings=True)
    return [float(vecs[0] @ v) for v in vecs[1:]]


def suggest_cos(text: str, outcomes: list[dict[str, Any]], allowed: list[str] | None = None) -> list[str]:
    """Closest CO first; two entries when the top two are close."""
    pool = [o for o in outcomes if not allowed or o["co_id"] in allowed] or outcomes
    scores = _embedding_scores(text, pool)
    close = CLOSE
    if scores is None:
        scores = _lexical_scores(text, pool)
        close = 0.15  # lexical scores are coarser
    ranked = sorted(zip(scores, (o["co_id"] for o in pool)), key=lambda x: -x[0])
    out = [ranked[0][1]]
    if len(ranked) > 1 and ranked[0][0] - ranked[1][0] <= close:
        out.append(ranked[1][1])
    return out
