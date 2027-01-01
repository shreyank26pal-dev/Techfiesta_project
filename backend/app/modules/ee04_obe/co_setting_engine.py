"""Feature 1.1 (CO Setting) diagnostics, multi-option drafting, prospective preview & refinement."""

import hashlib
import re
from typing import Any
from uuid import uuid4

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.orm import Session

from app.core.models import CoreCourse, CoreProgramOutcome
from app.modules.ee04_obe.co_candidate_pipeline import generate_graded_candidates
from app.modules.ee04_obe.models import ObeCoDraftSession, ObeCourseOutcome, ObeDocument
from app.shared.llm_client import llm_client
from app.shared.rag import DEFAULT_MAX_CONTEXT_CHARS, build_document_context

BLOOM_LEVELS = {
    "L1_REMEMBER": 1,
    "L2_UNDERSTAND": 2,
    "L3_APPLY": 3,
    "L4_ANALYZE": 4,
    "L5_EVALUATE": 5,
    "L6_CREATE": 6,
}

# Curated engineering Bloom action verbs -> (level_code, numeric_tier, tooltip)
BLOOM_VERB_LEXICON: dict[str, tuple[str, int, str]] = {
    "define": ("L1_REMEMBER", 1, "L1 Remember: tests recall of definitions or facts."),
    "list": ("L1_REMEMBER", 1, "L1 Remember: tests enumeration of memorized concepts."),
    "recall": ("L1_REMEMBER", 1, "L1 Remember: tests basic retrieval of information."),
    "identify": ("L1_REMEMBER", 1, "L1 Remember: tests recognizing core elements."),
    "explain": ("L2_UNDERSTAND", 2, "L2 Understand: tests conceptual explanation in student's own words."),
    "describe": ("L2_UNDERSTAND", 2, "L2 Understand: tests structured comprehension."),
    "classify": ("L2_UNDERSTAND", 2, "L2 Understand: tests grouping concepts by criteria."),
    "summarize": ("L2_UNDERSTAND", 2, "L2 Understand: tests concise synthesis of ideas."),
    "compare": ("L2_UNDERSTAND", 2, "L2 Understand: tests contrasting two approaches."),
    "implement": ("L3_APPLY", 3, "L3 Apply: directly measurable via coding, derivations, or worked problems."),
    "apply": ("L3_APPLY", 3, "L3 Apply: tests using concepts to solve engineering problems."),
    "construct": ("L3_APPLY", 3, "L3 Apply: tests building structures, models, or circuits."),
    "solve": ("L3_APPLY", 3, "L3 Apply: tests numerical or algorithmic problem-solving."),
    "use": ("L3_APPLY", 3, "L3 Apply: tests practical application of a technique."),
    "demonstrate": ("L3_APPLY", 3, "L3 Apply: tests operational execution of a method."),
    "analyze": ("L4_ANALYZE", 4, "L4 Analyze: tests breaking down complexity, bottlenecks, or trade-offs."),
    "analyse": ("L4_ANALYZE", 4, "L4 Analyze: tests breaking down complexity, bottlenecks, or trade-offs."),
    "differentiate": ("L4_ANALYZE", 4, "L4 Analyze: tests distinguishing mechanisms and failure modes."),
    "inspect": ("L4_ANALYZE", 4, "L4 Analyze: tests diagnostic examination of systems."),
    "debug": ("L4_ANALYZE", 4, "L4 Analyze: tests root-cause isolation."),
    "evaluate": ("L5_EVALUATE", 5, "L5 Evaluate: tests judging trade-offs against engineering criteria."),
    "justify": ("L5_EVALUATE", 5, "L5 Evaluate: tests defending an architectural or algorithmic choice."),
    "benchmark": ("L5_EVALUATE", 5, "L5 Evaluate: tests comparative performance validation."),
    "critique": ("L5_EVALUATE", 5, "L5 Evaluate: tests rigorous assessment of solutions."),
    "design": ("L6_CREATE", 6, "L6 Create: tests synthesizing original systems, algorithms, or architectures."),
    "develop": ("L6_CREATE", 6, "L6 Create: tests creating complete working artifacts."),
    "formulate": ("L6_CREATE", 6, "L6 Create: tests inventing models or problem formulations."),
    "architect": ("L6_CREATE", 6, "L6 Create: tests end-to-end system design."),
}

VAGUE_VERBS: dict[str, tuple[str, str]] = {
    "understand": ("Implement", "Vague verb 'understand' cannot be directly observed in exams; replace with a measurable verb like 'Explain' (L2) or 'Implement' (L3)."),
    "know": ("Identify", "Vague verb 'know' is unmeasurable; replace with 'Identify' (L1) or 'Apply' (L3)."),
    "learn": ("Demonstrate", "Vague verb 'learn' describes a process, not an exam-measurable outcome; replace with 'Demonstrate' or 'Implement'."),
    "grasp": ("Explain", "Vague verb 'grasp' is informal; replace with 'Explain' (L2) or 'Analyze' (L4)."),
    "appreciate": ("Evaluate", "Vague verb 'appreciate' is subjective; replace with 'Evaluate' (L5) or 'Compare' (L2)."),
    "familiarize": ("Use", "Passive verb 'familiarize' is hard to grade; replace with 'Use' or 'Implement' (L3)."),
}


class _GeneratedCOItem(BaseModel):
    co_code: str
    statement: str
    bloom_target_level: str = "L3_APPLY"
    phrasing_rationale: str = ""


class _GeneratedOption(BaseModel):
    option_id: str
    label: str
    outcomes: list[_GeneratedCOItem]


class _LLMCOGenerationPayload(BaseModel):
    options: list[_GeneratedOption] = Field(default_factory=list)


def analyze_co_statement(co_code: str, statement: str, phrasing_rationale: str = "") -> dict[str, Any]:
    """Run deterministic Bloom verb highlighting, vague-verb detection & packed-CO checks."""
    highlights: list[dict[str, Any]] = []
    flags: list[dict[str, Any]] = []
    detected_blooms: list[tuple[str, int]] = []

    for match in re.finditer(r"\b[A-Za-z]+\b", statement):
        word = match.group(0)
        lower = word.lower()
        start, end = match.start(), match.end()

        if lower in VAGUE_VERBS:
            replacement, tip = VAGUE_VERBS[lower]
            highlights.append({
                "start": start,
                "end": end,
                "text": word,
                "kind": "VAGUE_VERB",
                "tooltip": tip,
                "suggested_replacement": replacement,
            })
            flags.append({
                "code": "VAGUE_VERB",
                "severity": "WARNING",
                "message": f"Vague word '{word}' detected. Suggested fix: '{replacement}'.",
            })
        elif lower in BLOOM_VERB_LEXICON:
            level_code, tier, tip = BLOOM_VERB_LEXICON[lower]
            detected_blooms.append((level_code, tier))
            highlights.append({
                "start": start,
                "end": end,
                "text": word,
                "kind": "BLOOM_VERB",
                "tooltip": f"{tip} {phrasing_rationale}".strip(),
                "suggested_replacement": None,
            })

    # Detect multi-outcome packed COs: >= 2 distinct Bloom/vague action clauses joined by 'and' / ';'
    action_words = [h for h in highlights if h["kind"] in {"BLOOM_VERB", "VAGUE_VERB"}]
    if len(action_words) >= 2 and (" and " in statement.lower() or ";" in statement or "," in statement):
        flags.append({
            "code": "PACKED_OUTCOMES",
            "severity": "WARNING",
            "message": f"Multiple outcomes packed into {co_code} ({', '.join(a['text'] for a in action_words)}). Consider splitting into separate COs.",
        })

    # Grammar/phrasing span: check missing measurable context or overly long statement
    if len(statement.split()) > 26:
        flags.append({
            "code": "TOO_VERBOSE",
            "severity": "INFO",
            "message": "CO exceeds 26 words; concise single-sentence outcomes improve QP alignment.",
        })
    elif phrasing_rationale and not any(h["kind"] == "GRAMMAR_NOTE" for h in highlights):
        # Attach phrasing rationale on the final noun/clause span for hover explainability
        tail_start = max(0, len(statement) - min(24, len(statement)))
        highlights.append({
            "start": tail_start,
            "end": len(statement),
            "text": statement[tail_start:],
            "kind": "PHRASING_NOTE",
            "tooltip": phrasing_rationale,
            "suggested_replacement": None,
        })

    primary_bloom = max(detected_blooms, key=lambda x: x[1])[0] if detected_blooms else "L2_UNDERSTAND"
    quality_score = 1.0
    for f in flags:
        quality_score -= 0.18 if f["severity"] == "WARNING" else 0.05
    quality_score = round(max(0.35, min(1.0, quality_score)), 2)

    return {
        "co_code": co_code,
        "statement": statement,
        "bloom_target_level": primary_bloom,
        "bloom_tier": BLOOM_LEVELS.get(primary_bloom, 2),
        "quality_score": quality_score,
        "highlights": highlights,
        "flags": flags,
    }


def check_bloom_progression(diagnosed_cos: list[dict[str, Any]]) -> dict[str, Any]:
    """Verify CO1 -> COn scales upward from lower to higher Bloom levels."""
    tiers = [int(c.get("bloom_tier", 2)) for c in diagnosed_cos]
    if len(tiers) <= 1:
        return {"levels": tiers, "is_climbing": True, "warning": None}

    is_climbing = tiers[-1] > tiers[0] and max(tiers) >= 4
    drops = [
        f"{diagnosed_cos[i]['co_code']} (L{tiers[i]}) -> {diagnosed_cos[i+1]['co_code']} (L{tiers[i+1]})"
        for i in range(len(tiers) - 1)
        if tiers[i + 1] < tiers[i] - 1
    ]
    warning = None
    if drops:
        warning = f"Sharp cognitive drop detected: {', '.join(drops)}. COs should scale bottom-to-top."
    elif not is_climbing:
        warning = "COs stay relatively flat in Bloom's taxonomy; aim to climb from L1/L2 up to L4/L5/L6."

    return {"levels": tiers, "is_climbing": is_climbing and not drops, "warning": warning}


def compute_prospective_preview(
    co_code: str,
    new_statement: str,
    new_bloom_level: str,
    previous_statement: str | None,
    older_attainment_pct: float | None,
    program_outcomes: list[CoreProgramOutcome],
) -> dict[str, Any]:
    """Predict semantic drift, PO shift & historical difficulty BEFORE final approval."""
    similarity = 1.0
    drift_risk = "NONE"
    if previous_statement and previous_statement.strip():
        vec = TfidfVectorizer(stop_words="english")
        try:
            mat = vec.fit_transform([previous_statement, new_statement])
            similarity = round(float(cosine_similarity(mat[0:1], mat[1:2])[0][0]), 3)
        except ValueError:
            similarity = 0.5
        if similarity < 0.35:
            drift_risk = "HIGH"
        elif similarity < 0.65:
            drift_risk = "MEDIUM"
        else:
            drift_risk = "LOW"

    # Match candidate POs via TF-IDF similarity against NBA/Dept PO descriptions
    predicted_po_shift: dict[str, int] = {}
    if program_outcomes:
        corpus = [new_statement] + [f"{po.title} {po.description}" for po in program_outcomes]
        try:
            vec = TfidfVectorizer(stop_words="english")
            mat = vec.fit_transform(corpus)
            sims = cosine_similarity(mat[0:1], mat[1:]).flatten()
            for po, score in zip(program_outcomes, sims):
                if score >= 0.16:
                    predicted_po_shift[po.code] = 3
                elif score >= 0.08:
                    predicted_po_shift[po.code] = 2
                elif score >= 0.03:
                    predicted_po_shift[po.code] = 1
        except ValueError:
            pass

    if not predicted_po_shift and program_outcomes:
        predicted_po_shift = {program_outcomes[0].code: 2}

    tier = BLOOM_LEVELS.get(new_bloom_level, 3)
    difficulty_note = "No prior cohort attainment provided; baseline looks balanced."
    if older_attainment_pct is not None:
        if older_attainment_pct < 60.0 and tier >= 4:
            difficulty_note = (
                f"Prior {co_code} attainment was {older_attainment_pct:.1f}%. Raising to {new_bloom_level} "
                "without prerequisite scaffolding risks low attainment."
            )
        elif older_attainment_pct < 60.0:
            difficulty_note = (
                f"Prior {co_code} attainment was {older_attainment_pct:.1f}%. Added clearer action phrasing to aid assessment alignment."
            )
        else:
            difficulty_note = f"Prior {co_code} attainment was {older_attainment_pct:.1f}% (healthy baseline)."

    return {
        "semantic_similarity_to_previous": similarity,
        "question_bank_drift_risk": drift_risk,
        "predicted_po_shift": predicted_po_shift,
        "historical_difficulty_note": difficulty_note,
    }


def _enrich_option(
    option: _GeneratedOption,
    previous_by_code: dict[str, str],
    older_by_code: dict[str, float],
    program_outcomes: list[CoreProgramOutcome],
) -> dict[str, Any]:
    diagnosed_list: list[dict[str, Any]] = []
    for item in option.outcomes:
        diag = analyze_co_statement(item.co_code, item.statement, item.phrasing_rationale)
        preview = compute_prospective_preview(
            co_code=item.co_code,
            new_statement=item.statement,
            new_bloom_level=diag["bloom_target_level"],
            previous_statement=previous_by_code.get(item.co_code),
            older_attainment_pct=older_by_code.get(item.co_code),
            program_outcomes=program_outcomes,
        )
        diagnosed_list.append({**diag, "prospective_preview": preview})

    return {
        "option_id": option.option_id,
        "label": option.label,
        "bloom_progression": check_bloom_progression(diagnosed_list),
        "outcomes": diagnosed_list,
    }


def generate_co_setting_session(
    db: Session,
    course_id: str,
    syllabus_text: str,
    syllabus_doc_id: str | None,
    older_co_attainment: dict[str, float],
    guiding_prompt: str,
    current_co_draft: list[dict[str, str]],
    doc_ids: list[str] | None = None,
    context_notes: list[str] | None = None,
) -> dict[str, Any]:
    """Validate >=1 optional input, run first-view diagnostics, generate 3 options & save session."""
    doc_ids = doc_ids or []
    context_notes = [n.strip() for n in (context_notes or []) if n and n.strip()]
    combined_prompt = "\n".join(p for p in [guiding_prompt.strip(), *context_notes] if p)

    if not any([syllabus_text.strip(), syllabus_doc_id, doc_ids, older_co_attainment, combined_prompt, current_co_draft]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "AT_LEAST_ONE_OPTIONAL_INPUT_REQUIRED",
                    "message": "Provide at least one optional input: syllabus, older CO attainment, guiding prompt, context notes, or current CO draft.",
                    "details": {},
                }
            },
        )

    has_diagrams = False
    diagram_previews_b64: list[dict[str, str]] = []
    all_doc_ids = list(dict.fromkeys(([syllabus_doc_id] if syllabus_doc_id else []) + doc_ids))
    rag_documents: list[dict[str, Any]] = []
    if syllabus_text.strip():
        rag_documents.append(
            {
                "doc_id": "inline-syllabus",
                "original_filename": "Syllabus Text",
                "raw_text": syllabus_text.strip(),
            }
        )
    if all_doc_ids:
        docs = db.query(ObeDocument).filter(ObeDocument.id.in_(all_doc_ids)).all()
        for doc in docs:
            payload = doc.extracted_payload or {}
            raw = payload.get("raw_text", "")
            if raw.strip():
                rag_documents.append(
                    {
                        "doc_id": doc.id,
                        "original_filename": doc.original_filename,
                        "raw_text": raw,
                        "sections": payload.get("sections", []),
                    }
                )
            if payload.get("has_images_or_diagrams"):
                has_diagrams = True
                for img in payload.get("diagram_previews_b64", []):
                    if len(diagram_previews_b64) < 3:
                        diagram_previews_b64.append(img)
    guiding_prompt = combined_prompt

    pos = db.query(CoreProgramOutcome).all()
    po_summary = "\n".join(f"- {p.code}: {p.title}" for p in pos[:14])

    # Optional first-view diagnostics on existing reviewed/drafted COs
    first_view_diagnostics = [
        analyze_co_statement(c.get("co_code", f"CO{i}"), c.get("statement", ""))
        for i, c in enumerate(current_co_draft, start=1)
        if c.get("statement", "").strip()
    ]

    previous_by_code = {c.get("co_code", ""): c.get("statement", "") for c in current_co_draft}
    course = db.query(CoreCourse).filter(CoreCourse.id == course_id).first()
    rag_query = "\n".join(
        part
        for part in [
            f"Course: {course.code} {course.title}" if course else "",
            f"Guiding prompt: {guiding_prompt}" if guiding_prompt else "",
            "Context notes: " + " | ".join(context_notes) if context_notes else "",
            "Current CO draft: "
            + " | ".join(f"{c.get('co_code', '')}: {c.get('statement', '')}" for c in current_co_draft)
            if current_co_draft
            else "",
            "Weak attainment: "
            + ", ".join(f"{k} ({v}%)" for k, v in older_co_attainment.items())
            if older_co_attainment
            else "",
        ]
        if part
    )
    built_context = build_document_context(
        rag_documents,
        rag_query,
        top_k=8,
        max_chars=DEFAULT_MAX_CONTEXT_CHARS,
    )
    syllabus_text = built_context.text
    context_meta = built_context.to_meta()

    saved_outcomes = (
        db.query(ObeCourseOutcome).filter(ObeCourseOutcome.course_id == course_id).all()
    )
    existing_codes: list[str] = [row.co_code for row in saved_outcomes] + [
        str(c.get("co_code") or "") for c in current_co_draft
    ]
    numeric_codes: list[int] = []
    for code in existing_codes:
        match = re.search(r"(\d+)", code or "")
        if match:
            numeric_codes.append(int(match.group(1)))
    if current_co_draft:
        target_co_code = str(current_co_draft[0].get("co_code") or "").strip()
        current_statement = str(current_co_draft[0].get("statement") or "").strip()
        if not target_co_code:
            target_co_code = f"CO{(max(numeric_codes) + 1) if numeric_codes else 1}"
    else:
        target_co_code = f"CO{(max(numeric_codes) + 1) if numeric_codes else 1}"
        current_statement = ""

    course_label = f"{course.code} {course.title}" if course else course_id
    older_context = ", ".join(f"{k}: {v}%" for k, v in older_co_attainment.items())
    selected_cos = [
        f"{str(c.get('co_code') or '').strip()}: {str(c.get('statement') or '').strip()}"
        for c in current_co_draft
        if str(c.get("statement") or "").strip()
    ]
    generation = generate_graded_candidates(
        course_label=course_label,
        po_summary=po_summary,
        context_text=syllabus_text,
        guiding_prompt=guiding_prompt,
        notes=context_notes,
        selected_cos=selected_cos,
        current_statement=current_statement,
        target_co_code=target_co_code,
        older_context=older_context,
    )

    routing_dict = dict(generation.get("model_routing") or {})
    routing_dict["modality"] = "diagram_or_image" if has_diagrams else "text"
    if has_diagrams:
        routing_dict["routing_reason"] = (
            f"{routing_dict.get('routing_reason', '')} Diagram/image document detected."
        ).strip()
    if generation.get("model_used"):
        routing_dict["model_used"] = generation["model_used"]

    option_models = []
    for idx, cand in enumerate(generation["selected"][:3]):
        letter = chr(ord("a") + idx)
        option_models.append(
            _GeneratedOption(
                option_id=f"opt-{letter}",
                label=f"Draft {idx + 1}",
                outcomes=[
                    _GeneratedCOItem(
                        co_code=target_co_code,
                        statement=cand["statement"],
                        bloom_target_level=cand.get("bloom_target_level", "L3_APPLY"),
                        phrasing_rationale="",
                    )
                ],
            )
        )
    enriched_options = [
        _enrich_option(opt, previous_by_code, older_co_attainment, pos)
        for opt in option_models
    ]
    for idx, enriched in enumerate(enriched_options):
        if idx >= len(generation["selected"]):
            break
        cand = generation["selected"][idx]
        for outcome in enriched.get("outcomes", []):
            outcome["quality_score"] = round(float(cand["score"]) / 100.0, 4)

    session = ObeCoDraftSession(
        id=str(uuid4()),
        course_id=course_id,
        iteration=1,
        inputs_snapshot_json={
            "older_co_attainment": older_co_attainment,
            "guiding_prompt": guiding_prompt,
            "current_co_draft": current_co_draft,
            "previous_by_code": previous_by_code,
            "model_routing": routing_dict,
            "doc_ids": all_doc_ids,
            "context_meta": context_meta,
            "target_co_code": target_co_code,
            "candidate_diagnostics": {
                "total_candidates": len(generation.get("candidates", [])),
                "passable_count": generation.get("passable_count", 0),
                "repair_rounds": generation.get("repair_rounds", 0),
                "candidates": [
                    {
                        "id": c.get("id"),
                        "strategy": c.get("strategy"),
                        "score": c.get("score"),
                        "passable": c.get("passable"),
                        "flagged_criteria": c.get("flagged_criteria", []),
                        "statement": c.get("statement"),
                    }
                    for c in generation.get("candidates", [])
                ],
            },
        },
        draft_options_json=enriched_options,
        revision_history_json=[],
        status="ACTIVE",
    )
    db.add(session)
    db.commit()

    return {
        "session_id": session.id,
        "course_id": course_id,
        "iteration": session.iteration,
        "status": session.status,
        "first_view_diagnostics": first_view_diagnostics,
        "draft_options": enriched_options,
        "model_routing": routing_dict,
        "context_meta": context_meta,
    }


def refine_co_setting_session(
    db: Session,
    session_id: str,
    selected_option_id: str,
    nl_prompt: str,
    bloom_target: str | None = None,
    target_co_codes: list[str] | None = None,
    locked_co_codes: list[str] | None = None,
) -> dict[str, Any]:
    """Recursively refine selected COs using NL feedback + optional Bloom level target."""
    session = db.query(ObeCoDraftSession).filter(ObeCoDraftSession.id == session_id).first()
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "SESSION_NOT_FOUND", "message": "CO draft session not found.", "details": {}}},
        )

    options = session.draft_options_json or []
    base_opt = next((o for o in options if o["option_id"] == selected_option_id), options[0] if options else None)
    if not base_opt:
        raise HTTPException(status_code=400, detail={"error": {"code": "NO_OPTIONS", "message": "No draft options in session.", "details": {}}})

    locked_set = {c.upper() for c in (locked_co_codes or [])}
    target_set = {c.upper() for c in (target_co_codes or [])}
    snap = session.inputs_snapshot_json or {}
    older_by_code = snap.get("older_co_attainment", {})
    previous_by_code = {o["co_code"]: o["statement"] for o in base_opt["outcomes"]}
    pos = db.query(CoreProgramOutcome).all()

    # Save current iteration into revision history before mutating
    history = list(session.revision_history_json or [])
    history.append({"iteration": session.iteration, "draft_options": options, "nl_prompt": nl_prompt, "bloom_target": bloom_target})

    bloom_verb_for_target = {
        "L1_REMEMBER": "Identify",
        "L2_UNDERSTAND": "Explain",
        "L3_APPLY": "Implement",
        "L4_ANALYZE": "Analyze",
        "L5_EVALUATE": "Evaluate",
        "L6_CREATE": "Design",
    }

    refined_outcomes: list[_GeneratedCOItem] = []
    for o in base_opt["outcomes"]:
        code = o["co_code"].upper()
        stmt = o["statement"]
        if code in locked_set or (target_set and code not in target_set):
            refined_outcomes.append(_GeneratedCOItem(co_code=code, statement=stmt, bloom_target_level=o["bloom_target_level"], phrasing_rationale="Pinned/unchanged during refinement."))
            continue

        new_stmt = stmt
        if bloom_target and bloom_target.upper() in bloom_verb_for_target:
            new_verb = bloom_verb_for_target[bloom_target.upper()]
            words = stmt.split(" ", 1)
            new_stmt = f"{new_verb} {words[1]}" if len(words) > 1 else f"{new_verb} {stmt}"

        if nl_prompt.strip():
            clean_note = nl_prompt.strip().rstrip(".")
            lower_note = clean_note.lower()
            if any(k in lower_note for k in ("concise", "short", "brief", "compress", "trim")):
                # Deterministic concise rewrite when offline: strip parentheticals/filler clauses
                compact = re.sub(r"\s*\([^)]*\)", "", new_stmt)
                compact = re.sub(r",?\s+(?:such as|including|in order to|for balanced)\s+[^.;]+", "", compact, flags=re.IGNORECASE)
                compact = compact.split(",")[0].strip().rstrip(".")
                words = compact.split()
                if len(words) > 9:
                    compact = " ".join(words[:8])
                new_stmt = compact + "."
            elif len(new_stmt.split()) < 18:
                new_stmt = f"{new_stmt.rstrip('.')} ({clean_note})."

        refined_outcomes.append(
            _GeneratedCOItem(
                co_code=code,
                statement=new_stmt,
                bloom_target_level=(bloom_target or o["bloom_target_level"]).upper(),
                phrasing_rationale=f"Refined per instruction: '{nl_prompt or bloom_target}'.",
            )
        )

    fallback = {
        "options": [
            {
                "option_id": f"opt-refined-v{session.iteration + 1}",
                "label": f"Refined Draft (v{session.iteration + 1})",
                "outcomes": [r.model_dump() for r in refined_outcomes],
            }
        ]
    }
    generated, routing_info = llm_client.generate_structured_with_meta(
        prompt=(
            f"Refine unlocked COs per prompt '{nl_prompt}' and Bloom target '{bloom_target}'. "
            f"Locked COs (do not change): {sorted(locked_set)}. Base COs: {base_opt['outcomes']}."
        ),
        response_schema=_LLMCOGenerationPayload,
        cache_key=f"co_refine_{session.id}_{session.iteration}_{nl_prompt[:30]}_{bloom_target}",
        fallback_payload=fallback,
        has_images_or_diagrams=False,
    )

    routing_dict = {
        "model_used": routing_info.model_used,
        "modality": routing_info.modality,
        "routing_reason": routing_info.routing_reason,
    }

    enriched = [
        _enrich_option(opt, previous_by_code, older_by_code, pos)
        for opt in generated.options
    ]
    session.iteration += 1
    session.revision_history_json = history
    session.draft_options_json = enriched
    db.commit()

    return {
        "session_id": session.id,
        "course_id": session.course_id,
        "iteration": session.iteration,
        "status": session.status,
        "first_view_diagnostics": [],
        "draft_options": enriched,
        "model_routing": routing_dict,
    }


def terminate_and_commit_session(
    db: Session,
    session_id: str,
    selected_option_id: str,
    final_status: str = "APPROVED",
) -> list[ObeCourseOutcome]:
    """Terminate 1.1 refinement at any step and commit COs into the course's available CO list."""
    session = db.query(ObeCoDraftSession).filter(ObeCoDraftSession.id == session_id).first()
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "SESSION_NOT_FOUND", "message": "CO draft session not found.", "details": {}}},
        )

    options = session.draft_options_json or []
    chosen = next((o for o in options if o["option_id"] == selected_option_id), options[0] if options else None)
    if not chosen:
        raise HTTPException(status_code=400, detail={"error": {"code": "NO_OPTIONS", "message": "No draft options to commit.", "details": {}}})

    snap = session.inputs_snapshot_json or {}
    older_map = snap.get("older_co_attainment", {})
    committed: list[ObeCourseOutcome] = []

    for item in chosen["outcomes"]:
        co_code = item["co_code"].upper()
        existing = (
            db.query(ObeCourseOutcome)
            .filter(ObeCourseOutcome.course_id == session.course_id, ObeCourseOutcome.co_code == co_code)
            .first()
        )
        if existing:
            existing.statement = item["statement"]
            existing.bloom_target_level = item["bloom_target_level"]
            existing.quality_score = item.get("quality_score", 0.9)
            existing.quality_feedback = {"highlights": item.get("highlights", []), "flags": item.get("flags", [])}
            existing.older_attainment_pct = older_map.get(co_code, existing.older_attainment_pct)
            existing.status = final_status
            committed.append(existing)
        else:
            co_id = f"co-{session.course_id.removeprefix('course-')}-{co_code.lower()}"
            row = ObeCourseOutcome(
                id=co_id,
                course_id=session.course_id,
                co_code=co_code,
                statement=item["statement"],
                bloom_target_level=item["bloom_target_level"],
                quality_score=item.get("quality_score", 0.9),
                quality_feedback={"highlights": item.get("highlights", []), "flags": item.get("flags", [])},
                older_attainment_pct=older_map.get(co_code),
                status=final_status,
            )
            db.add(row)
            committed.append(row)

    session.status = "TERMINATED_COMMITTED"
    db.commit()
    return committed
