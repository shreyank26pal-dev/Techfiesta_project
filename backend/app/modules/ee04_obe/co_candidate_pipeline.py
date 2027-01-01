"""Generate 6 CO candidates with hidden drafting strategies, grade them, and surface 3 passable ones."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from typing import Any

import requests

from app.core.config import get_settings
from app.modules.ee04_obe.system_one_analyzer import (
    CRITERIA,
    CRITERION_NAMES,
    CRITERION_REASONS,
    QUESTIONS,
    compute_co_score,
)
from app.shared.nvidia_chat import chat_json

TOTAL_CANDIDATES = 6
MIN_PASSABLE = 3
PASS_SCORE = 70.0

# Hidden drafting strategies. Never exposed in API responses or UI labels.
STRATEGIES: dict[str, dict[str, str]] = {
    "A": {
        "name": "grounded_repair",
        "instruction": (
            "Grounded repair: fix the outcome's flagged issues and preserve its intended "
            "technical topic, but ground the wording in the attached document context rather "
            "than copying the flawed source wording."
        ),
    },
    "B": {
        "name": "elevated",
        "instruction": (
            "Elevated: rewrite toward a higher Bloom level aligned with the course target "
            "and attached context, using a higher-order measurable verb while keeping the "
            "topic relevant to the selected COs."
        ),
    },
    "C": {
        "name": "assessment_ready",
        "instruction": (
            "Assessment-ready: make the performance explicit and directly examinable by stating "
            "a clear condition and standard/criterion drawn from the attached context."
        ),
    },
}


def _normalize_candidates(
    raw_candidates: Any,
    *,
    target_co_code: str,
    source_statement: str,
) -> list[dict[str, Any]]:
    items = raw_candidates if isinstance(raw_candidates, list) else []
    normalized: list[dict[str, Any]] = []
    strategy_cycle = ["A", "A", "B", "B", "C", "C"]
    seen_statements: set[str] = set()

    def bloom_for(statement: str) -> str:
        try:
            from app.modules.ee04_obe.co_setting_engine import analyze_co_statement

            return analyze_co_statement(target_co_code, statement).get("bloom_target_level", "L3_APPLY")
        except Exception:
            return "L3_APPLY"

    for idx in range(TOTAL_CANDIDATES):
        raw = items[idx] if idx < len(items) and isinstance(items[idx], dict) else {}
        statement = str(raw.get("statement") or "").strip()
        if statement.lower().startswith("students will be able to"):
            statement = statement[len("students will be able to") :].strip()
        if not statement:
            continue
        key = statement.lower()
        if key in seen_statements:
            continue
        seen_statements.add(key)
        strategy = str(raw.get("strategy") or strategy_cycle[len(normalized) % 6]).upper()
        if strategy not in STRATEGIES:
            strategy = strategy_cycle[len(normalized) % 6]
        bloom = str(raw.get("bloom_target_level") or "").strip() or bloom_for(statement)
        normalized.append(
            {
                "id": f"c{len(normalized) + 1}",
                "co_code": target_co_code,
                "strategy": strategy,
                "statement": statement,
                "bloom_target_level": bloom,
                "source_statement": source_statement,
            }
        )
        if len(normalized) >= TOTAL_CANDIDATES:
            break
    return normalized


def _extract_candidate_list(parsed: Any) -> list[Any]:
    if isinstance(parsed, list):
        return parsed
    if isinstance(parsed, dict):
        for key in ("candidates", "outcomes", "repairs", "drafts", "items"):
            value = parsed.get(key)
            if isinstance(value, list):
                return value
    return []


def _generation_prompt(
    *,
    course_label: str,
    po_summary: str,
    context_text: str,
    guiding_prompt: str,
    notes: list[str],
    selected_cos: list[str],
    current_statement: str,
    target_co_code: str,
    older_context: str,
) -> str:
    notes_block = "\n".join(f"- {n}" for n in notes)
    selected_block = "\n".join(f"- {item}" for item in selected_cos) or "(none selected)"
    current_block = (
        f"Target outcome to improve/repair ({target_co_code}): {current_statement}"
        if current_statement
        else f"No existing statement for {target_co_code}; draft a new outcome grounded in the attached context."
    )
    strategy_lines = "\n".join(
        f"- Style {sid} ({STRATEGIES[sid]['name']}): {STRATEGIES[sid]['instruction']}"
        for sid in ("A", "B", "C")
    )
    return (
        "You are an engineering curriculum designer drafting ONE Course Outcome.\n"
        f"Course: {course_label}\n"
        f"Program outcomes:\n{po_summary}\n"
        f"Attached document context (retrieved, cited):\n{context_text or '(none)'}\n"
        f"Selected COs on the workspace (for alignment and coverage; do not merely copy their wording):\n"
        f"{selected_block}\n"
        f"Teacher prompt / context notes:\n{guiding_prompt or ''}\n{notes_block}\n"
        f"Historical attainment: {older_context or '(none)'}\n"
        f"{current_block}\n\n"
        f"Generate exactly {TOTAL_CANDIDATES} DISTINCT candidate statements for {target_co_code}: "
        "2 candidates for each hidden drafting style (A, B, C). The style names must not appear "
        "inside the statements.\n"
        f"{strategy_lines}\n\n"
        "Relevance requirements:\n"
        "- Ground every candidate in the attached document context (topics, skills, tools, and "
        "assessment expectations actually present in the cited text) AND align it with the selected COs.\n"
        "- Do not invent generic topics that are absent from the attached context, and do not merely "
        "paraphrase the selected COs; combine both sources into useful new/repaired outcomes.\n\n"
        "Every candidate statement MUST:\n"
        "- start with one observable, measurable action verb;\n"
        "- have a concrete object/topic;\n"
        "- express a single assessable outcome (no compound two-verb outcomes);\n"
        "- avoid vague verbs (understand, know, learn, appreciate) and vague quantifiers "
        "(some, several, many, various, appropriate, etc.);\n"
        "- stay within a realistic single course-unit scope and be 8-24 words long.\n\n"
        "Return ONLY valid JSON in this shape:\n"
        '{"candidates":[{"id":"c1","strategy":"A","statement":"...",'
        '"bloom_target_level":"L3_APPLY"}, ... 6 items total]}\n'
    )


def _repair_prompt(
    failing: list[dict[str, Any]],
    *,
    course_label: str,
    context_text: str,
    selected_cos: list[str] | None = None,
) -> str:
    lines: list[str] = []
    for item in failing:
        flaws = "; ".join(
            f"{CRITERION_NAMES.get(qid, qid)} ({CRITERION_REASONS.get(qid, '')})"
            for qid in item.get("flagged_criteria", [])
        )
        lines.append(
            f'- id={item["id"]} style={item["strategy"]} score={item["score"]} '
            f'statement="{item["statement"]}" flaws={flaws or "low quality score"}'
        )
    selected_block = "\n".join(f"- {item}" for item in (selected_cos or [])) or "(none selected)"
    return (
        f"Rewrite the failing Course Outcome candidates for {course_label}. "
        "Fix every listed flaw while keeping the candidate relevant to BOTH the attached "
        "document context and the selected COs. Preserve each candidate's hidden drafting style.\n"
        f"Attached document context:\n{context_text[:3500]}\n\n"
        f"Selected COs (alignment context):\n{selected_block}\n\n"
        "Failing candidates:\n"
        + "\n".join(lines)
        + "\n\nKeep one observable verb, concrete object, single assessable outcome, "
        "no vague words, 8-24 words.\n"
        "Return ONLY valid JSON: "
        '{"repairs":[{"id":"c1","statement":"...","bloom_target_level":"L3_APPLY"}, ...]}'
    )


def _grade_one(candidate: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    api_key = settings.nvidia_api_key or ""
    statement = candidate["statement"]
    criteria_probs: dict[str, float | None] = {}
    flagged: list[str] = []
    score = 0.0

    if api_key:
        try:
            response = requests.post(
                settings.decision_api_url,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.decision_model,
                    "state": {"course_outcome": statement},
                    "questions": QUESTIONS,
                },
                timeout=15.0,
            )
            response.raise_for_status()
            answers = response.json().get("answers", {}) or {}
            probs: list[float] = []
            for qid, *_ in CRITERIA:
                raw_prob = (answers.get(qid) or {}).get("noul")
                if raw_prob is None:
                    criteria_probs[qid] = None
                    continue
                prob = float(raw_prob)
                criteria_probs[qid] = round(prob, 4)
                probs.append(prob)
                if prob >= settings.decision_threshold:
                    flagged.append(qid)
            score = float(compute_co_score(probs))
        except Exception:
            api_key = ""

    if not api_key:
        # Deterministic local fallback when the decision service is unavailable.
        try:
            from app.modules.ee04_obe.co_setting_engine import analyze_co_statement

            diag = analyze_co_statement(candidate.get("co_code", "CO1"), statement)
            score = float(diag.get("quality_score", 0.8)) * 100.0
            flag_codes = {f.get("code") for f in diag.get("flags", [])}
            if "VAGUE_VERB" in flag_codes:
                flagged.append("non_observable_verb")
            if "PACKED_OUTCOMES" in flag_codes:
                flagged.append("compound_outcome")
            if "TOO_VERBOSE" in flag_codes:
                flagged.append("scope_error")
        except Exception:
            score = 50.0

    return {
        **candidate,
        "score": int(round(score)),
        "criteria": criteria_probs,
        "flagged_criteria": sorted(set(flagged)),
        "passable": bool(score >= PASS_SCORE and not flagged),
    }


def _grade_all(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not candidates:
        return []
    workers = min(6, len(candidates))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(_grade_one, candidates))


def generate_graded_candidates(
    *,
    course_label: str,
    po_summary: str,
    context_text: str,
    guiding_prompt: str,
    notes: list[str],
    selected_cos: list[str] | None = None,
    current_statement: str,
    target_co_code: str,
    older_context: str,
) -> dict[str, Any]:
    """Generate 6 candidates, grade all, and return the top 3 by score."""
    selected_cos = selected_cos or []
    prompt = _generation_prompt(
        course_label=course_label,
        po_summary=po_summary,
        context_text=context_text,
        guiding_prompt=guiding_prompt,
        notes=notes,
        selected_cos=selected_cos,
        current_statement=current_statement,
        target_co_code=target_co_code,
        older_context=older_context,
    )
    parsed, model_used = chat_json(prompt, max_tokens=5000, temperature=0.45)
    raw_list = _extract_candidate_list(parsed)
    candidates = _normalize_candidates(
        raw_list,
        target_co_code=target_co_code,
        source_statement=current_statement,
    )
    candidates = _grade_all(candidates)

    repair_rounds = 0
    max_repair_rounds = 3
    while sum(1 for c in candidates if c["passable"]) < MIN_PASSABLE and repair_rounds < max_repair_rounds:
        repair_rounds += 1
        failing = [c for c in candidates if not c["passable"]]
        repaired_parsed, repair_model = chat_json(
            _repair_prompt(
                failing,
                course_label=course_label,
                context_text=context_text,
                selected_cos=selected_cos,
            )
            + "\nReply with the JSON object only; no explanation.",
            max_tokens=6000,
            temperature=0.3,
        )
        if repair_model and not model_used:
            model_used = repair_model
        repairs = _extract_candidate_list(repaired_parsed)
        if not repairs:
            break
        by_id = {c["id"]: c for c in candidates}
        updated: list[dict[str, Any]] = []
        for repair in repairs:
            if not isinstance(repair, dict):
                continue
            rid = str(repair.get("id") or "")
            statement = str(repair.get("statement") or "").strip()
            target = next((c for c in failing if c["id"] == rid), None)
            if target is None or not statement:
                continue
            replacement = {
                **target,
                "statement": statement,
                "bloom_target_level": str(repair.get("bloom_target_level") or target["bloom_target_level"]),
            }
            by_id[target["id"]] = replacement
            updated.append(replacement)
        if not updated:
            break
        graded = _grade_all(updated)
        for item in graded:
            by_id[item["id"]] = item
        candidates = [by_id[f"c{i}"] for i in range(1, TOTAL_CANDIDATES + 1) if f"c{i}" in by_id]

    passable = [c for c in candidates if c["passable"]]
    if len(passable) >= MIN_PASSABLE:
        pool = passable
    else:
        pool = sorted(candidates, key=lambda c: (-c["score"], c["id"]))[:MIN_PASSABLE]

    # Rank all candidates purely by quality score and keep the top 3 distinct outcomes.
    ranked = sorted(pool, key=lambda item: (-item["score"], item["id"]))
    selected: list[dict[str, Any]] = []
    seen_statements: set[str] = set()
    for candidate in ranked:
        key = candidate["statement"].lower()
        if key in seen_statements:
            continue
        seen_statements.add(key)
        selected.append(candidate)
        if len(selected) == MIN_PASSABLE:
            break

    # If duplicate statements reduced the list below 3, backfill from remaining candidates.
    if len(selected) < MIN_PASSABLE:
        for candidate in sorted(candidates, key=lambda item: (-item["score"], item["id"])):
            key = candidate["statement"].lower()
            if key in seen_statements:
                continue
            seen_statements.add(key)
            selected.append(candidate)
            if len(selected) == MIN_PASSABLE:
                break

    return {
        "selected": selected[:MIN_PASSABLE],
        "candidates": candidates,
        "model_used": model_used,
        "repair_rounds": repair_rounds,
        "passable_count": sum(1 for c in candidates if c["passable"]),
        "model_routing": {
            "model_used": model_used or "deterministic-fallback",
            "modality": "text",
            "routing_reason": (
                f"NVIDIA lite chat model generated {TOTAL_CANDIDATES} candidates; "
                "System One decision model graded all candidates and selected the top 3."
                if model_used
                else "NVIDIA chat unavailable; graded locally and selected the top 3."
            ),
        },
    }
