"""System One CO analyzer ported from root analyze.py."""

from __future__ import annotations

import asyncio
import math
import os
import re
from typing import Any

import httpx
from fastapi import HTTPException, status

from app.core.config import get_settings

DEFAULT_DECISION_URL = "https://integrate.api.nvidia.com/v1/systemone"
DEFAULT_DECISION_MODEL = "nvidia/nemotron-3.5-decision-8b"
DEFAULT_THRESHOLD = 0.5
DEFAULT_REGION_THRESHOLD = 0.5
HIGHLIGHT_MIN_THRESHOLD = 0.2
MAX_CHOICE_OPTIONS = 256  # endpoint limit per choice/score question

# Each noul (yes/no) question asks whether that flaw applies to the course outcome.
# (question id, criterion name, question, true description, false description)
CRITERIA: list[tuple[str, str, str, str, str]] = [
    (
        "not_an_outcome",
        "Not an outcome",
        "Is the text merely a topic, syllabus item, or activity list with no statement of what a student will be able to do?",
        "The text only lists topics, syllabus units, or class activities (e.g. 'Week 3: databases', 'lectures and labs', "
        "or 'singly and doubly linked lists') with no assessable student action or performance.",
        "The text states an assessable student action or skill (with or without the prefix 'Students will be able to'), "
        "e.g. 'Implement linked lists' or 'Analyze sorting complexity'.",
    ),
    (
        "non_observable_verb",
        "Non-observable verb",
        "Is the main action verb non-observable or unmeasurable, such as 'understand', 'know', 'learn', or 'appreciate'?",
        "The main verb describes an internal mental state that cannot be directly observed or graded, e.g. 'understand', "
        "'know', 'learn', 'appreciate', 'grasp', or 'be aware of'.",
        "The main verb describes an observable, verifiable performance, e.g. 'define', 'explain', 'implement', "
        "'calculate', 'solve', 'analyze', 'evaluate', or 'design'. Ignore non-verb mentions.",
    ),
    (
        "missing_object",
        "Missing object",
        "Does the main action verb lack any concrete object, topic, or content to act on?",
        "The main verb has nothing specific to act on, leaving the performance undefined, e.g. 'Students will be able to analyze.' "
        "or 'Demonstrate effectively.'",
        "The main verb acts on a stated object, concept, or task, e.g. 'analyze database schemas' or "
        "'implement linked lists using dynamic pointer allocation'.",
    ),
    (
        "compound_outcome",
        "Compound outcome",
        "Does the course outcome require two or more separate action verbs (distinct assessable tasks), rather than one action verb applied to a compound topic or list of items?",
        "Two or more distinct action verbs or separate assessable performances are combined in one outcome, e.g. "
        "'design a schema and evaluate its performance' or 'implement sorting algorithms and analyze their complexity'. "
        "A student could clearly pass one task and fail the other.",
        "There is only one main action verb / one core performance, even if it acts on multiple related nouns, "
        "subtopics, variants, or tools joined by 'and' or 'using' — e.g. 'implement singly and doubly linked lists "
        "using dynamic pointer allocation' or 'analyze time and space complexity' is NOT a compound outcome.",
    ),
    (
        "ambiguity",
        "Ambiguity",
        "Does the wording leave the core task or target genuinely unclear, supporting two or more conflicting interpretations?",
        "Key wording is vague or double-meaning so an assessor and student could reasonably pursue completely different tasks, "
        "e.g. 'handle data properly' or 'work with systems'.",
        "The wording has one clear technical meaning in context, even if it uses standard domain phrases like "
        "'dynamic pointer allocation', 'asymptotic notation', or 'balanced retrieval'.",
    ),
    (
        "scope_error",
        "Scope error",
        "Is the scope of the course outcome clearly unrealistic for a single course unit — either impossibly broad or trivially narrow?",
        "The scope spans an entire discipline (e.g. 'master all of computer science') or is trivially minor "
        "(e.g. 'open a text editor').",
        "The scope matches a normal single-module or course-level topic, such as implementing linked lists, "
        "normalizing database relations, or analyzing CPU scheduling.",
    ),
    (
        "vague_quantifiers",
        "Vague quantifiers",
        "Does the course outcome use imprecise quantifier words such as 'some', 'several', 'many', 'few', 'various', 'appropriate', or 'etc.'?",
        "The outcome explicitly contains vague quantifier or degree words such as 'some', 'several', 'many', 'few', "
        "'various', 'appropriate', 'suitable', 'properly', or 'etc.' instead of specific terms or counts.",
        "The outcome contains no vague quantifier words; any quantities or qualifiers are specific technical terms or absent.",
    ),
]

CRITERION_NAMES: dict[str, str] = {qid: name for qid, name, *_ in CRITERIA}
CRITERION_REASONS: dict[str, str] = {
    "not_an_outcome": "Reads as a topic, syllabus item, or activity rather than an assessable student action.",
    "non_observable_verb": "The main verb describes an internal state that cannot be directly observed or graded.",
    "missing_object": "The main action verb has no concrete object or content to act on.",
    "compound_outcome": "Combines two or more separate action verbs that should be assessed independently.",
    "ambiguity": "Key wording is unclear and supports conflicting interpretations of the task.",
    "scope_error": "The scope is unrealistic for a single course unit—too broad or too narrow.",
    "vague_quantifiers": "Uses imprecise quantifier or degree words instead of specific terms or counts.",
}

QUESTIONS: dict[str, dict[str, Any]] = {
    qid: {
        "type": "noul",
        "instructions": question,
        "criteria": {"true": true_desc, "false": false_desc},
    }
    for qid, _, question, true_desc, false_desc in CRITERIA
}

# Follow-up choice questions: which region of the course outcome causes a flagged flaw?
REGION_INSTRUCTIONS: dict[str, str] = {
    "not_an_outcome": "Which word or phrase in the course outcome names a topic or activity rather than an assessable student action?",
    "non_observable_verb": "Which word or phrase in the course outcome is a main verb such as 'understand' or 'know' that cannot be observed or measured?",
    "missing_object": "Which word or phrase in the course outcome is an action verb with no concrete object after it?",
    "compound_outcome": "Which word or phrase in the course outcome introduces a SECOND distinct action verb or separate performance (NOT just a paired noun, variant, or tool like 'and doubly linked lists')?",
    "ambiguity": "Which word or phrase in the course outcome makes the core task genuinely unclear or open to conflicting interpretations?",
    "scope_error": "Which word or phrase in the course outcome makes the scope impossibly broad for one course or trivially narrow?",
    "vague_quantifiers": "Which word or phrase in the course outcome is an imprecise quantifier word such as 'some', 'several', 'many', 'various', 'appropriate', or 'etc.'?",
}
NONE_REGION = "No specific word or phrase; the flaw is absent or applies to the outcome as a whole."


def _get_config() -> dict[str, Any]:
    settings = get_settings()
    api_key = (settings.nvidia_api_key or os.environ.get("NVIDIA_API_KEY", "")).strip()
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": {
                    "code": "MISSING_NVIDIA_API_KEY",
                    "message": "Missing NVIDIA_API_KEY (set it in .env).",
                    "details": {},
                }
            },
        )
    url = (settings.decision_api_url or os.environ.get("DECISION_API_URL", "")).strip() or DEFAULT_DECISION_URL
    model = (settings.decision_model or os.environ.get("DECISION_MODEL", "")).strip() or DEFAULT_DECISION_MODEL
    context = (settings.context_prompt or os.environ.get("CONTEXT_PROMPT", "")).strip()
    threshold = settings.decision_threshold
    region_threshold = settings.region_threshold
    return {
        "api_key": api_key,
        "url": url,
        "model": model,
        "context": context,
        "threshold": threshold if 0.0 <= threshold <= 1.0 else DEFAULT_THRESHOLD,
        "region_threshold": region_threshold if 0.0 <= region_threshold <= 1.0 else DEFAULT_REGION_THRESHOLD,
    }


def build_state(course_outcome: str, context: str) -> dict[str, str]:
    state = {"course_outcome": course_outcome}
    if context:
        state["additional_context"] = context
    return state


def build_spans(text: str) -> list[tuple[str, str, int, int, str]]:
    """Candidate regions of the verbatim: each word and each adjacent word pair."""
    words = [(m.start(), m.end()) for m in re.finditer(r"[^\W_][\w'’\-]*", text)]
    spans = [
        (f"w{i}", text[start:end], start, end, f'"{text[start:end]}" (word {i + 1})')
        for i, (start, end) in enumerate(words)
    ]
    pairs = [
        (
            f"w{i}_{i + 1}",
            text[words[i][0] : words[i + 1][1]],
            words[i][0],
            words[i + 1][1],
            f'"{text[words[i][0]:words[i + 1][1]]}" (words {i + 1}-{i + 2})',
        )
        for i in range(len(words) - 1)
    ]
    if len(spans) + len(pairs) + 1 > MAX_CHOICE_OPTIONS:
        return spans[: MAX_CHOICE_OPTIONS - 1]
    return spans + pairs


def pick_regions(
    region_answers: dict[str, Any],
    flagged: list[str],
    spans: list[tuple[str, str, int, int, str]],
    threshold: float,
    criterion_scores: dict[str, float] | None = None,
) -> list[tuple[int, int, str, float]]:
    """Highest-probability non-overlapping spans at or above threshold."""
    by_id = {sid: (start, end) for sid, _, start, end, _ in spans}
    scores = criterion_scores or {}
    hits: list[tuple[int, int, str, float]] = []
    for qid in flagged:
        answer = region_answers.get(f"{qid}_region", {}) or {}
        probabilities = answer.get("probabilities") or {}
        if probabilities:
            chosen = [
                (sid, float(p))
                for sid, p in probabilities.items()
                if sid != "none" and sid in by_id and float(p) >= threshold
            ]
        else:
            choice = answer.get("choice")
            chosen = [(choice, 1.0)] if choice in by_id else []
        for sid, p in chosen:
            start, end = by_id[sid]
            hits.append((start, end, qid, p))

    picked: list[tuple[int, int, str, float]] = []
    for hit in sorted(hits, key=lambda h: (-scores.get(h[2], 0.0), -h[3])):
        start, end = hit[0], hit[1]
        if all(end <= s or start >= e for s, e, _, _ in picked):
            picked.append(hit)
    return sorted(picked)


def annotate(text: str, spans: list[tuple[int, int]]) -> str:
    out: list[str] = []
    pos = 0
    for start, end in spans:
        out.append(text[pos:start])
        out.append(f"[[{text[start:end]}]]")
        pos = end
    out.append(text[pos:])
    return "".join(out)


def compute_co_score(probabilities: list[float]) -> int:
    """Compute a single 0-100 quality score where flagged/high error probabilities dominate.

    Uses the Root Mean Square (RMS) of the 7 flaw probabilities so squaring
    emphasizes large flaw probabilities over low/clean ones:
        score = round(100 * (1 - sqrt(mean(p_i^2))))
    """
    if not probabilities:
        return 0
    clamped = [max(0.0, min(1.0, float(p))) for p in probabilities]
    rms_penalty = math.sqrt(sum(p * p for p in clamped) / len(clamped))
    return int(round(max(0.0, min(100.0, (1.0 - rms_penalty) * 100.0))))


async def _decision_request(
    client: httpx.AsyncClient,
    config: dict[str, Any],
    state: dict[str, str],
    questions: dict[str, Any],
) -> dict[str, Any]:
    payload = {"model": config["model"], "state": state, "questions": questions}
    try:
        response = await client.post(
            config["url"],
            headers={"Authorization": f"Bearer {config['api_key']}"},
            json=payload,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text if exc.response is not None else str(exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                "error": {
                    "code": "SYSTEM_ONE_ERROR",
                    "message": f"Decision request failed: {detail}",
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
                    "message": f"Decision request failed: {exc}",
                    "details": {},
                }
            },
        ) from exc
    data = response.json()
    return data.get("answers", {}) or {}


async def _analyze_single(
    client: httpx.AsyncClient,
    config: dict[str, Any],
    co_code: str,
    statement: str,
) -> dict[str, Any]:
    cleaned = statement.strip()
    if not cleaned:
        return {
            "co_code": co_code,
            "statement": statement,
            "score": 0,
            "criteria": {},
            "flagged_criteria": [],
            "flagged_regions": [],
            "annotated_statement": statement,
        }

    state = build_state(cleaned, config["context"])
    answers = await _decision_request(client, config, state, QUESTIONS)

    criteria_probs: dict[str, float | None] = {}
    criterion_scores: dict[str, float] = {}
    answered_probs: list[float] = []
    flagged: list[str] = []
    highlight_candidates: list[str] = []

    for qid, *_ in CRITERIA:
        raw_prob = (answers.get(qid) or {}).get("noul")
        if raw_prob is None:
            criteria_probs[qid] = None
        else:
            prob = float(raw_prob)
            criteria_probs[qid] = round(prob, 4)
            criterion_scores[qid] = prob
            answered_probs.append(prob)
            if prob >= config["threshold"]:
                flagged.append(qid)
            if prob > HIGHLIGHT_MIN_THRESHOLD:
                highlight_candidates.append(qid)

    score = compute_co_score(answered_probs)

    flagged_regions: list[dict[str, Any]] = []
    annotated_statement = cleaned
    if highlight_candidates:
        spans = build_spans(cleaned)
        if spans:
            region_questions: dict[str, Any] = {}
            for qid in highlight_candidates:
                region_criteria = {"none": NONE_REGION}
                region_criteria.update({sid: desc for sid, _, _, _, desc in spans})
                region_questions[f"{qid}_region"] = {
                    "type": "choice",
                    "instructions": REGION_INSTRUCTIONS[qid],
                    "criteria": region_criteria,
                }
            region_answers = await _decision_request(client, config, state, region_questions)
            picked = pick_regions(
                region_answers,
                highlight_candidates,
                spans,
                config["region_threshold"],
                criterion_scores=criterion_scores,
            )
            if picked:
                flagged_regions = [
                    {
                        "criterion_id": qid,
                        "criterion_name": CRITERION_NAMES[qid],
                        "probability": round(probability, 4),
                        "criterion_score": round(criterion_scores.get(qid, probability), 4),
                        "severity": "error" if criterion_scores.get(qid, 0.0) > config["threshold"] else "warning",
                        "reason": CRITERION_REASONS[qid],
                        "start": start,
                        "end": end,
                        "text": cleaned[start:end],
                    }
                    for start, end, qid, probability in picked
                ]
                annotated_statement = annotate(cleaned, [(s, e) for s, e, _, _ in picked])

    return {
        "co_code": co_code,
        "statement": cleaned,
        "score": score,
        "criteria": criteria_probs,
        "flagged_criteria": flagged,
        "flagged_regions": flagged_regions,
        "annotated_statement": annotated_statement,
    }


async def analyze_course_outcomes_system_one(
    course_id: str,
    outcomes: list[tuple[str, str]],
) -> dict[str, Any]:
    """Analyze each selected CO using NVIDIA System One, mirroring analyze.py."""
    config = _get_config()
    async with httpx.AsyncClient(timeout=30.0) as client:
        results = await asyncio.gather(
            *[_analyze_single(client, config, co_code, statement) for co_code, statement in outcomes]
        )
    return {
        "course_id": course_id,
        "model": config["model"],
        "threshold": config["threshold"],
        "region_threshold": config["region_threshold"],
        "outcomes": list(results),
    }
