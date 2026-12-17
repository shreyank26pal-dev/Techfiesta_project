"""Personalized learning path generation, adaptive difficulty & reassessment engine."""

from datetime import datetime, timezone
from uuid import uuid4
from fastapi import HTTPException, status
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.core import database as core_database
from app.core.database import engine
from app.core.event_bus import event_bus
from app.modules.ee01_learning.graph_service import (
    get_ordered_prerequisite_chain,
    isolate_root_concept_gap,
)
from app.modules.ee01_learning.mastery_engine import update_concept_mastery
from app.modules.ee01_learning.models import (
    LrnConcept,
    LrnLearningPath,
    LrnPathStep,
    LrnQuizAttempt,
    LrnStudentMastery,
)
from app.modules.ee01_learning.quiz_bank import get_questions_for_concept
from app.modules.ee01_learning.schemas import (
    LearningPathResponse,
    PathStepDTO,
    QuestionFeedbackDTO,
    QuizQuestionPublicDTO,
    QuizStartResponse,
    QuizSubmitRequest,
    QuizSubmitResponse,
    ResourceItem,
)
from app.shared.contracts import (
    DiagnosedRootConceptDTO,
    InterventionAssignedEvent,
    ReassessmentCompletedEvent,
)

DIFFICULTY_ORDER = ["EASY", "MEDIUM", "HARD"]


def _fetch_faculty_lesson_materials(db: Session, course_id: str, co_id: str) -> list[dict]:
    """Read-only lookup of EE04 Faculty lesson plan materials if obe_lesson_plans exists."""
    try:
        if not inspect(engine).has_table("obe_lesson_plans"):
            return []
        rows = db.execute(
            text(
                "SELECT topic, materials_json FROM obe_lesson_plans "
                "WHERE course_id = :cid AND co_id = :coid LIMIT 5"
            ),
            {"cid": course_id, "coid": co_id},
        ).fetchall()
        materials: list[dict] = []
        for topic, mats in rows:
            if isinstance(mats, list):
                for m in mats:
                    materials.append(
                        {
                            "title": m.get("title", topic),
                            "resource_type": m.get("type", "FACULTY_NOTE"),
                            "url_or_ref": m.get("url", ""),
                            "summary": f"Faculty CO material for {topic}",
                            "source": "EE04_LESSON_PLAN",
                        }
                    )
        return materials
    except Exception:
        return []


def _difficulty_for_mastery(mastery: float) -> str:
    if mastery < 0.45:
        return "EASY"
    if mastery < 0.72:
        return "MEDIUM"
    return "HARD"


def _step_up(diff: str) -> str:
    idx = DIFFICULTY_ORDER.index(diff) if diff in DIFFICULTY_ORDER else 1
    return DIFFICULTY_ORDER[min(2, idx + 1)]


def _step_down(diff: str) -> str:
    idx = DIFFICULTY_ORDER.index(diff) if diff in DIFFICULTY_ORDER else 1
    return DIFFICULTY_ORDER[max(0, idx - 1)]


def serialize_learning_path(db: Session, path: LrnLearningPath) -> LearningPathResponse:
    """Serialize LrnLearningPath with ordered steps and concept names."""
    steps = (
        db.query(LrnPathStep)
        .filter(LrnPathStep.path_id == path.id)
        .order_by(LrnPathStep.step_order.asc())
        .all()
    )
    concept_ids = {s.concept_id for s in steps}
    if path.diagnosed_root_concept_id:
        concept_ids.add(path.diagnosed_root_concept_id)

    concepts = (
        db.query(LrnConcept).filter(LrnConcept.id.in_(list(concept_ids))).all()
        if concept_ids
        else []
    )
    names = {c.id: c.name for c in concepts}

    return LearningPathResponse(
        id=path.id,
        student_id=path.student_id,
        course_id=path.course_id,
        intervention_id=path.intervention_id,
        target_co_id=path.target_co_id,
        target_co_code=path.target_co_code,
        diagnosed_root_concept_id=path.diagnosed_root_concept_id,
        diagnosed_root_concept_name=names.get(path.diagnosed_root_concept_id) if path.diagnosed_root_concept_id else None,
        explanation=path.explanation,
        baseline_score_pct=path.baseline_score_pct,
        reassessment_score_pct=path.reassessment_score_pct,
        status=path.status,
        created_at=path.created_at,
        steps=[
            PathStepDTO(
                id=s.id,
                step_order=s.step_order,
                concept_id=s.concept_id,
                concept_name=names.get(s.concept_id, s.concept_id),
                step_type=s.step_type,  # type: ignore[arg-type]
                title=s.title,
                target_difficulty=s.target_difficulty,  # type: ignore[arg-type]
                status=s.status,  # type: ignore[arg-type]
                resources=[ResourceItem.model_validate(r) for r in (s.resources_json or [])],
            )
            for s in steps
        ],
    )


def generate_learning_path(
    db: Session,
    student_id: str,
    course_id: str,
    target_co_id: str,
    target_co_code: str = "CO3",
    intervention_id: str | None = None,
    suspected_weak_concepts: list[str] | None = None,
    baseline_score_pct: float = 32.5,
    evidence_summary: list[str] | None = None,
) -> LearningPathResponse:
    """Create a 4-stage personalized pathway anchored to COs and prerequisite dependencies."""
    if intervention_id:
        existing = (
            db.query(LrnLearningPath)
            .filter(LrnLearningPath.intervention_id == intervention_id)
            .first()
        )
        if existing:
            return serialize_learning_path(db, existing)

    prereqs, targets = get_ordered_prerequisite_chain(
        db, course_id, target_co_id=target_co_id, suspected_slugs=suspected_weak_concepts
    )
    if not targets and not prereqs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "NO_CONCEPTS_FOR_CO", "message": "No concepts mapped to target CO/course.", "details": {"course_id": course_id, "target_co_id": target_co_id}}},
        )

    root_concept = isolate_root_concept_gap(db, course_id, student_id, prereqs, targets)
    target_concept = targets[0] if targets else prereqs[-1]
    review_concept = root_concept or target_concept

    mastery_rows = (
        db.query(LrnStudentMastery)
        .filter(LrnStudentMastery.student_id == student_id)
        .all()
    )
    mastery_map = {m.concept_id: m.mastery_score for m in mastery_rows}
    root_mastery = mastery_map.get(review_concept.id, 0.4)

    prereq_names = " -> ".join(c.name for c in (prereqs[-2:] + [target_concept]))
    evidence_note = f" Evidence: {'; '.join(evidence_summary)}." if evidence_summary else ""
    explanation = (
        f"Recommended because {target_co_code} baseline was {baseline_score_pct:.1f}%. "
        f"Dependency trace ({prereq_names}) flags '{review_concept.name}' "
        f"(current mastery {int(root_mastery * 100)}%) as the primary foundational focus.{evidence_note}"
    )

    path = LrnLearningPath(
        id=str(uuid4()),
        student_id=student_id,
        course_id=course_id,
        intervention_id=intervention_id,
        target_co_id=target_co_id,
        target_co_code=target_co_code,
        diagnosed_root_concept_id=review_concept.id,
        explanation=explanation,
        baseline_score_pct=baseline_score_pct,
        status="DIAGNOSING",
    )
    db.add(path)
    db.flush()

    faculty_materials = _fetch_faculty_lesson_materials(db, course_id, target_co_id)
    review_resources = list(review_concept.learning_resources or []) + faculty_materials

    steps = [
        LrnPathStep(
            id=str(uuid4()),
            path_id=path.id,
            step_order=1,
            concept_id=review_concept.id,
            step_type="DIAGNOSTIC",
            title=f"Prerequisite Diagnostic Probe ({review_concept.name} -> {target_concept.name})",
            target_difficulty="EASY",
            status="ACTIVE",
            resources_json=[],
        ),
        LrnPathStep(
            id=str(uuid4()),
            path_id=path.id,
            step_order=2,
            concept_id=review_concept.id,
            step_type="CONCEPT_REVIEW",
            title=f"Foundational Refresher: {review_concept.name}",
            target_difficulty=_difficulty_for_mastery(root_mastery),
            status="LOCKED",
            resources_json=review_resources,
        ),
        LrnPathStep(
            id=str(uuid4()),
            path_id=path.id,
            step_order=3,
            concept_id=target_concept.id,
            step_type="ADAPTIVE_PRACTICE",
            title=f"Adaptive Practice: {target_concept.name}",
            target_difficulty=_difficulty_for_mastery(mastery_map.get(target_concept.id, 0.4)),
            status="LOCKED",
            resources_json=list(target_concept.learning_resources or []),
        ),
        LrnPathStep(
            id=str(uuid4()),
            path_id=path.id,
            step_order=4,
            concept_id=target_concept.id,
            step_type="REASSESSMENT",
            title=f"{target_co_code} Mastery Reassessment",
            target_difficulty="MEDIUM",
            status="LOCKED",
            resources_json=[],
        ),
    ]
    for s in steps:
        db.add(s)

    db.commit()
    return serialize_learning_path(db, path)


def start_step_quiz(db: Session, path_id: str, step_id: str, student_id: str) -> QuizStartResponse:
    """Create or return an active quiz attempt calibrated to the step's role and mastery."""
    path = db.query(LrnLearningPath).filter(LrnLearningPath.id == path_id).first()
    if not path or path.student_id != student_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"error": {"code": "PATH_NOT_FOUND", "message": "Learning path not found.", "details": {}}})

    step = db.query(LrnPathStep).filter(LrnPathStep.id == step_id, LrnPathStep.path_id == path_id).first()
    if not step:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"error": {"code": "STEP_NOT_FOUND", "message": "Path step not found.", "details": {}}})

    # For CONCEPT_REVIEW, mark review done immediately on open or allow quick check; still return 1 check question
    prereqs, targets = get_ordered_prerequisite_chain(db, path.course_id, target_co_id=path.target_co_id)

    questions: list[dict] = []
    if step.step_type == "DIAGNOSTIC":
        probe_concepts = (prereqs[-2:] if prereqs else []) + targets[:1]
        for c in probe_concepts:
            questions.extend(get_questions_for_concept(c.id, c.name, c.slug, preferred_difficulty="EASY", count=1))
    elif step.step_type == "CONCEPT_REVIEW":
        concept = db.query(LrnConcept).filter(LrnConcept.id == step.concept_id).first()
        if concept:
            questions.extend(get_questions_for_concept(concept.id, concept.name, concept.slug, preferred_difficulty="EASY", count=1))
    elif step.step_type == "ADAPTIVE_PRACTICE":
        root_c = db.query(LrnConcept).filter(LrnConcept.id == path.diagnosed_root_concept_id).first() if path.diagnosed_root_concept_id else None
        target_c = db.query(LrnConcept).filter(LrnConcept.id == step.concept_id).first()
        if root_c and target_c and root_c.id != target_c.id:
            questions.extend(get_questions_for_concept(root_c.id, root_c.name, root_c.slug, preferred_difficulty="MEDIUM", count=1))
        if target_c:
            questions.extend(get_questions_for_concept(target_c.id, target_c.name, target_c.slug, preferred_difficulty=step.target_difficulty, count=3))
    else:  # REASSESSMENT
        for c in (targets[:2] if targets else []):
            questions.extend(get_questions_for_concept(c.id, c.name, c.slug, preferred_difficulty="MEDIUM", count=2))
        if not questions:
            concept = db.query(LrnConcept).filter(LrnConcept.id == step.concept_id).first()
            if concept:
                questions.extend(get_questions_for_concept(concept.id, concept.name, concept.slug, preferred_difficulty="MEDIUM", count=3))

    attempt = LrnQuizAttempt(
        id=str(uuid4()),
        path_id=path.id,
        step_id=step.id,
        student_id=student_id,
        concept_id=step.concept_id,
        attempt_mode=step.step_type,
        questions_json=questions,
        answers_json=[],
        difficulty_progression=[step.target_difficulty],
    )
    db.add(attempt)
    db.commit()

    return QuizStartResponse(
        attempt_id=attempt.id,
        path_id=path.id,
        step_id=step.id,
        attempt_mode=step.step_type,
        initial_difficulty=step.target_difficulty,
        questions=[
            QuizQuestionPublicDTO(
                question_id=q["question_id"],
                concept_id=q["concept_id"],
                concept_name=q["concept_name"],
                difficulty=q["difficulty"],
                bloom_level=q["bloom_level"],
                prompt=q["prompt"],
                options=q["options"],
                hint=q["hint"],
            )
            for q in questions
        ],
    )


def submit_quiz_attempt(
    db: Session, attempt_id: str, student_id: str, payload: QuizSubmitRequest
) -> QuizSubmitResponse:
    """Grade quiz, adapt difficulty dynamically, update concept mastery, and emit closed-loop events."""
    attempt = db.query(LrnQuizAttempt).filter(LrnQuizAttempt.id == attempt_id).first()
    if not attempt or attempt.student_id != student_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"error": {"code": "ATTEMPT_NOT_FOUND", "message": "Quiz attempt not found.", "details": {}}})

    path = db.query(LrnLearningPath).filter(LrnLearningPath.id == attempt.path_id).first()
    step = db.query(LrnPathStep).filter(LrnPathStep.id == attempt.step_id).first()
    if not path or not step:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"error": {"code": "PATH_NOT_FOUND", "message": "Path or step missing.", "details": {}}})

    answer_map = {a.question_id: a.selected_index for a in payload.answers}
    feedback: list[QuestionFeedbackDTO] = []
    correct_count = 0
    current_diff = step.target_difficulty
    progression = [current_diff]
    consecutive_wins = 0
    consecutive_misses = 0
    diag_scores_by_concept: dict[str, list[float]] = {}
    persistent_flagged = False

    root_id_before = path.diagnosed_root_concept_id
    initial_root_mastery = 0.4
    if root_id_before:
        m_row = db.query(LrnStudentMastery).filter(
            LrnStudentMastery.student_id == student_id,
            LrnStudentMastery.concept_id == root_id_before,
        ).first()
        if m_row:
            initial_root_mastery = m_row.mastery_score

    for q in attempt.questions_json:
        sel = answer_map.get(q["question_id"], -1)
        is_correct = sel == q["correct_index"]
        if is_correct:
            correct_count += 1
            consecutive_wins += 1
            consecutive_misses = 0
            if consecutive_wins >= 2:
                current_diff = _step_up(current_diff)
                consecutive_wins = 0
        else:
            consecutive_misses += 1
            consecutive_wins = 0
            if consecutive_misses >= 2:
                current_diff = _step_down(current_diff)
                consecutive_misses = 0

        progression.append(current_diff)
        diag_scores_by_concept.setdefault(q["concept_id"], []).append(1.0 if is_correct else 0.0)

        updated_mastery = update_concept_mastery(
            db=db,
            student_id=student_id,
            concept_id=q["concept_id"],
            is_correct=is_correct,
            difficulty=q["difficulty"],
            course_id=path.course_id,
            intervention_id=path.intervention_id,
        )
        if updated_mastery.persistent_difficulty:
            persistent_flagged = True

        feedback.append(
            QuestionFeedbackDTO(
                question_id=q["question_id"],
                concept_name=q["concept_name"],
                difficulty=q["difficulty"],
                is_correct=is_correct,
                selected_index=sel,
                correct_index=q["correct_index"],
                explanation=q["explanation"],
            )
        )

    total = max(1, len(attempt.questions_json))
    score_pct = round((correct_count / total) * 100.0, 2)
    attempt.answers_json = [a.model_dump() for a in payload.answers]
    attempt.score_pct = score_pct
    attempt.difficulty_progression = progression
    attempt.completed_at = datetime.now(timezone.utc)

    diagnosed_name: str | None = None
    improvement_delta: float | None = None

    if step.step_type == "DIAGNOSTIC":
        avg_diag = {cid: sum(vals) / len(vals) for cid, vals in diag_scores_by_concept.items()}
        prereqs, targets = get_ordered_prerequisite_chain(db, path.course_id, target_co_id=path.target_co_id)
        root_c = isolate_root_concept_gap(db, path.course_id, student_id, prereqs, targets, diagnostic_scores=avg_diag)
        if root_c:
            path.diagnosed_root_concept_id = root_c.id
            diagnosed_name = root_c.name
        path.status = "ACTIVE"

    # Unlock next step when score >= 50% or step is DIAGNOSTIC/CONCEPT_REVIEW
    if step.step_type in {"DIAGNOSTIC", "CONCEPT_REVIEW"} or score_pct >= 50.0:
        step.status = "DONE"
        next_step = (
            db.query(LrnPathStep)
            .filter(LrnPathStep.path_id == path.id, LrnPathStep.step_order == step.step_order + 1)
            .first()
        )
        if next_step:
            next_step.status = "ACTIVE"
            next_step.target_difficulty = current_diff
            if next_step.step_type == "CONCEPT_REVIEW" and path.diagnosed_root_concept_id:
                next_step.concept_id = path.diagnosed_root_concept_id
            if next_step.step_type == "REASSESSMENT":
                path.status = "READY_FOR_REASSESSMENT"

    if step.step_type == "REASSESSMENT":
        step.status = "DONE"
        path.status = "COMPLETED"
        path.reassessment_score_pct = score_pct
        improvement_delta = round(score_pct - path.baseline_score_pct, 2)

        root_dto = None
        if path.diagnosed_root_concept_id:
            root_c = db.query(LrnConcept).filter(LrnConcept.id == path.diagnosed_root_concept_id).first()
            post_m = db.query(LrnStudentMastery).filter(
                LrnStudentMastery.student_id == student_id,
                LrnStudentMastery.concept_id == path.diagnosed_root_concept_id,
            ).first()
            if root_c:
                diagnosed_name = root_c.name
                root_dto = DiagnosedRootConceptDTO(
                    concept_id=root_c.id,
                    name=root_c.name,
                    initial_mastery=initial_root_mastery,
                    post_mastery=post_m.mastery_score if post_m else initial_root_mastery,
                )

        event_bus.publish(
            ReassessmentCompletedEvent(
                intervention_id=path.intervention_id,
                student_id=student_id,
                course_id=path.course_id,
                target_co_id=path.target_co_id,
                diagnosed_root_concept=root_dto,
                reassessment_score_pct=score_pct,
                baseline_score_pct=path.baseline_score_pct,
                improvement_delta_pct=improvement_delta,
                persistent_difficulty_flagged=persistent_flagged,
            )
        )

    db.commit()
    return QuizSubmitResponse(
        attempt_id=attempt.id,
        path_id=path.id,
        step_id=step.id,
        attempt_mode=attempt.attempt_mode,
        score_pct=score_pct,
        difficulty_progression=progression,
        diagnosed_root_concept_name=diagnosed_name,
        improvement_delta_pct=improvement_delta,
        persistent_difficulty_flagged=persistent_flagged,
        path_status=path.status,
        feedback=feedback,
    )


def on_intervention_assigned(event: InterventionAssignedEvent) -> None:
    """Automatically generate an EE01 learning path when EE07 assigns an intervention."""
    db = core_database.SessionLocal()
    try:
        target_co = event.target_co_ids[0] if event.target_co_ids else f"co-{event.course_id}-co3"
        generate_learning_path(
            db=db,
            student_id=event.student_id,
            course_id=event.course_id,
            target_co_id=target_co,
            target_co_code=target_co.split("-")[-1].upper() if "-" in target_co else "CO3",
            intervention_id=event.intervention_id,
            suspected_weak_concepts=event.suspected_weak_concepts,
            baseline_score_pct=event.baseline_score_pct,
            evidence_summary=event.risk_context.evidence_summary,
        )
    finally:
        db.close()
