"""NVIDIA System One (Nemotron Decision) CO-to-PO/PSO correlation mapper."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import os
from typing import Any

import httpx
from fastapi import HTTPException, status

from app.core.config import get_settings
from app.core.models import CoreCourse, CoreProgramOutcome
from app.modules.ee04_obe.models import ObeCourseOutcome
from app.modules.ee04_obe.system_one_analyzer import (
    DEFAULT_DECISION_MODEL,
    DEFAULT_DECISION_URL,
)

LEVEL_LABELS: dict[int, str] = {
    0: "N/A",
    1: "Low",
    2: "Medium",
    3: "High",
}


def get_nemotron_mapping_config() -> dict[str, str] | None:
    """Return NVIDIA System One config when an API key is configured, else None."""
    settings = get_settings()
    api_key = (settings.nvidia_api_key or os.environ.get("NVIDIA_API_KEY", "")).strip()
    if not api_key:
        return None
    url = (settings.decision_api_url or os.environ.get("DECISION_API_URL", "")).strip() or DEFAULT_DECISION_URL
    model = (settings.decision_model or os.environ.get("DECISION_MODEL", "")).strip() or DEFAULT_DECISION_MODEL
    return {"api_key": api_key, "url": url, "model": model}


def _build_po_questions(co_code: str, pos: list[CoreProgramOutcome]) -> dict[str, Any]:
    """Build one Nemotron 'choice' question (0/1/2/3) per PO/PSO for a single CO."""
    questions: dict[str, Any] = {}
    for po in pos:
        questions[po.code] = {
            "type": "choice",
            "instructions": (
                f"Rate the NBA correlation between this Course Outcome and {po.code} "
                f"({po.title}: {po.description})."
            ),
            "criteria": {
                "0": f"No correlation (NA): {co_code} does not meaningfully address {po.code} ({po.title}).",
                "1": f"Low correlation (1): {co_code} only slightly or indirectly supports {po.code} ({po.title}).",
                "2": f"Medium correlation (2): {co_code} moderately contributes to {po.code} ({po.title}).",
                "3": f"High correlation (3): {co_code} directly and strongly develops {po.code} ({po.title}).",
            },
        }
    return questions


def _extract_level_and_confidence(answer: dict[str, Any]) -> tuple[int, float | None]:
    """Extract winning integer correlation level (0..3) and confidence from a System One choice answer."""
    probabilities = answer.get("probabilities") or {}
    valid_probs: list[tuple[int, float]] = []
    for key, prob in probabilities.items():
        if str(key) in ("0", "1", "2", "3"):
            try:
                valid_probs.append((int(key), float(prob)))
            except (TypeError, ValueError):
                continue

    if valid_probs:
        best_level, best_prob = max(valid_probs, key=lambda item: item[1])
        return best_level, best_prob

    choice = str(answer.get("choice", "")).strip()
    if choice in ("0", "1", "2", "3"):
        return int(choice), None
    return 0, None


def _format_rationale(
    model: str,
    co_code: str,
    po: CoreProgramOutcome,
    level: int,
    confidence: float | None,
) -> str:
    """Format a concise human-readable rationale for the mapped cell."""
    label = LEVEL_LABELS.get(level, "N/A")
    conf_text = f", {round(confidence * 100)}% confidence" if confidence is not None else ""
    if level == 0:
        return f"Nemotron Decision ({model}) mapped {co_code} -> {po.code} ({po.title}) as N/A{conf_text}."
    return (
        f"Nemotron Decision ({model}) mapped {co_code} -> {po.code} ({po.title}) "
        f"at Level {level} ({label}{conf_text})."
    )


def _post_decision(
    config: dict[str, str],
    state: dict[str, str],
    questions: dict[str, Any],
) -> dict[str, Any]:
    """Send a synchronous System One decision request and return the answers map."""
    payload = {"model": config["model"], "state": state, "questions": questions}
    try:
        response = httpx.post(
            config["url"],
            headers={"Authorization": f"Bearer {config['api_key']}"},
            json=payload,
            timeout=30.0,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text if exc.response is not None else str(exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                "error": {
                    "code": "SYSTEM_ONE_ERROR",
                    "message": f"Nemotron CO-PO mapping failed: {detail}",
                    "details": {"status_code": exc.response.status_code if exc.response is not None else None},
                }
            },
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                "error": {
                    "code": "SYSTEM_ONE_UNREACHABLE",
                    "message": f"Nemotron CO-PO mapping failed: {exc}",
                    "details": {},
                }
            },
        ) from exc
    return response.json().get("answers", {}) or {}


def _map_single_co(
    config: dict[str, str],
    course: CoreCourse,
    co: ObeCourseOutcome,
    pos: list[CoreProgramOutcome],
    context_notes: str,
) -> dict[tuple[str, str], tuple[int, str]]:
    """Map one CO against every PO/PSO in a single Nemotron Decision call."""
    state: dict[str, str] = {
        "course": f"{course.code} - {course.title}",
        "course_outcome": f"{co.co_code}: {co.statement}",
        "bloom_level": co.bloom_target_level,
    }
    if context_notes.strip():
        state["additional_context"] = context_notes.strip()

    questions = _build_po_questions(co.co_code, pos)
    answers = _post_decision(config, state, questions)

    mapped: dict[tuple[str, str], tuple[int, str]] = {}
    for po in pos:
        answer = answers.get(po.code, {}) or {}
        level, confidence = _extract_level_and_confidence(answer)
        rationale = _format_rationale(config["model"], co.co_code, po, level, confidence)
        mapped[(co.co_code, po.code)] = (level, rationale)
    return mapped


def map_course_outcomes_nemotron(
    course: CoreCourse,
    cos: list[ObeCourseOutcome],
    pos: list[CoreProgramOutcome],
    context_notes: str = "",
) -> dict[tuple[str, str], tuple[int, str]] | None:
    """Map all CO x PO/PSO pairs via Nemotron Decision, or return None if no API key is set."""
    config = get_nemotron_mapping_config()
    if config is None or not cos or not pos:
        return None

    workers = min(6, len(cos))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        per_co_results = list(
            pool.map(
                lambda co: _map_single_co(config, course, co, pos, context_notes),
                cos,
            )
        )

    combined: dict[tuple[str, str], tuple[int, str]] = {}
    for part in per_co_results:
        combined.update(part)
    return combined
