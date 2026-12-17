"""Dynamic concept mastery tracking and persistent difficulty escalation for EE01."""

from uuid import uuid4
from sqlalchemy.orm import Session

from app.core import database as core_database
from app.core.event_bus import event_bus
from app.modules.ee01_learning.models import LrnConcept, LrnConceptCOMap, LrnStudentMastery
from app.modules.ee01_learning.schemas import MasteryItemDTO, PersistentDifficultyItemDTO
from app.core.models import CoreUser
from app.shared.contracts import (
    AssessmentProcessedEvent,
    DataProvenance,
    PersistentDifficultyEscalatedEvent,
)

DIFFICULTY_ALPHA = {
    "EASY": 0.18,
    "MEDIUM": 0.25,
    "HARD": 0.32,
}


def get_or_create_mastery(
    db: Session,
    student_id: str,
    concept_id: str,
    default_score: float = 0.5,
    default_provenance: str = DataProvenance.PREDICTED.value,
) -> LrnStudentMastery:
    """Fetch existing mastery row or initialize one cleanly."""
    row = (
        db.query(LrnStudentMastery)
        .filter(
            LrnStudentMastery.student_id == student_id,
            LrnStudentMastery.concept_id == concept_id,
        )
        .first()
    )
    if row is None:
        row = LrnStudentMastery(
            id=str(uuid4()),
            student_id=student_id,
            concept_id=concept_id,
            mastery_score=default_score,
            provenance=default_provenance,
            attempts_count=0,
            consecutive_failures=0,
            persistent_difficulty=False,
        )
        db.add(row)
        db.flush()
    return row


def update_concept_mastery(
    db: Session,
    student_id: str,
    concept_id: str,
    is_correct: bool,
    difficulty: str = "MEDIUM",
    course_id: str = "",
    intervention_id: str | None = None,
) -> LrnStudentMastery:
    """Apply BKT-lite exponential mastery update and escalate persistent struggles."""
    row = get_or_create_mastery(db, student_id, concept_id)
    alpha = DIFFICULTY_ALPHA.get(difficulty.upper(), 0.25)
    target = 1.0 if is_correct else 0.0
    updated = row.mastery_score + alpha * (target - row.mastery_score)
    row.mastery_score = round(max(0.05, min(0.99, updated)), 3)
    row.provenance = DataProvenance.OBSERVED.value
    row.attempts_count += 1
    row.consecutive_failures = 0 if is_correct else (row.consecutive_failures + 1)

    if row.attempts_count >= 3 and row.mastery_score < 0.50 and not row.persistent_difficulty:
        row.persistent_difficulty = True
        concept = db.query(LrnConcept).filter(LrnConcept.id == concept_id).first()
        event_bus.publish(
            PersistentDifficultyEscalatedEvent(
                student_id=student_id,
                course_id=course_id or (concept.course_id if concept else ""),
                intervention_id=intervention_id,
                concept_id=concept_id,
                concept_name=concept.name if concept else concept_id,
                attempts_count=row.attempts_count,
                current_mastery=row.mastery_score,
            )
        )
    elif row.mastery_score >= 0.65:
        row.persistent_difficulty = False

    db.flush()
    return row


def get_student_mastery_list(
    db: Session, student_id: str, course_id: str | None = None
) -> list[MasteryItemDTO]:
    """Return concept mastery items with CO mappings and provenance labels."""
    query = db.query(LrnConcept)
    if course_id:
        query = query.filter(LrnConcept.course_id == course_id)
    concepts = query.all()
    if not concepts:
        return []

    concept_ids = [c.id for c in concepts]
    mastery_rows = (
        db.query(LrnStudentMastery)
        .filter(
            LrnStudentMastery.student_id == student_id,
            LrnStudentMastery.concept_id.in_(concept_ids),
        )
        .all()
    )
    mastery_by_cid = {m.concept_id: m for m in mastery_rows}

    co_maps = db.query(LrnConceptCOMap).filter(LrnConceptCOMap.concept_id.in_(concept_ids)).all()
    cos_by_cid: dict[str, list[str]] = {}
    for m in co_maps:
        cos_by_cid.setdefault(m.concept_id, []).append(m.co_code)

    items: list[MasteryItemDTO] = []
    for c in concepts:
        m = mastery_by_cid.get(c.id)
        items.append(
            MasteryItemDTO(
                concept_id=c.id,
                concept_name=c.name,
                slug=c.slug,
                co_codes=sorted(set(cos_by_cid.get(c.id, []))),
                mastery_score=m.mastery_score if m else 0.5,
                provenance=m.provenance if m else DataProvenance.PREDICTED.value,
                attempts_count=m.attempts_count if m else 0,
                consecutive_failures=m.consecutive_failures if m else 0,
                persistent_difficulty=m.persistent_difficulty if m else False,
            )
        )
    return items


def list_persistent_difficulties(db: Session, course_id: str) -> list[PersistentDifficultyItemDTO]:
    """Return students flagged with persistent concept difficulty for faculty review."""
    concepts = db.query(LrnConcept).filter(LrnConcept.course_id == course_id).all()
    concept_map = {c.id: c for c in concepts}
    if not concept_map:
        return []

    flagged = (
        db.query(LrnStudentMastery)
        .filter(
            LrnStudentMastery.concept_id.in_(list(concept_map.keys())),
            LrnStudentMastery.persistent_difficulty.is_(True),
        )
        .all()
    )
    user_ids = list({f.student_id for f in flagged})
    users = db.query(CoreUser).filter(CoreUser.id.in_(user_ids)).all() if user_ids else []
    user_names = {u.id: u.full_name for u in users}

    return [
        PersistentDifficultyItemDTO(
            student_id=f.student_id,
            student_name=user_names.get(f.student_id, f.student_id),
            concept_id=f.concept_id,
            concept_name=concept_map[f.concept_id].name,
            mastery_score=f.mastery_score,
            attempts_count=f.attempts_count,
            consecutive_failures=f.consecutive_failures,
        )
        for f in flagged
    ]


def on_assessment_processed(event: AssessmentProcessedEvent) -> None:
    """Sync EE04 observed exam concept scores into EE01 student mastery."""
    db = core_database.SessionLocal()
    try:
        concepts = db.query(LrnConcept).filter(LrnConcept.course_id == event.course_id).all()
        by_slug = {c.slug.lower(): c for c in concepts}
        for score_item in event.student_co_scores:
            observed_ratio = round(max(0.05, min(0.99, score_item.score_pct / 100.0)), 3)
            for tag in score_item.concept_tags:
                concept = by_slug.get(tag.lower())
                if concept is None:
                    continue
                row = get_or_create_mastery(db, score_item.student_id, concept.id)
                row.mastery_score = observed_ratio
                row.provenance = DataProvenance.OBSERVED.value
        db.commit()
    finally:
        db.close()
