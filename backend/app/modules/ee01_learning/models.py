"""EE01 database models (lrn_*) owned exclusively by Personalized Learning."""

from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class LrnConcept(Base):
    __tablename__ = "lrn_concepts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    course_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    difficulty_base: Mapped[int] = mapped_column(Integer, default=1)
    learning_resources: Mapped[list] = mapped_column(JSON, default=list)


class LrnConceptEdge(Base):
    __tablename__ = "lrn_concept_edges"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    course_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    prerequisite_concept_id: Mapped[str] = mapped_column(ForeignKey("lrn_concepts.id"), nullable=False)
    dependent_concept_id: Mapped[str] = mapped_column(ForeignKey("lrn_concepts.id"), nullable=False)
    strength: Mapped[int] = mapped_column(Integer, default=2)


class LrnConceptCOMap(Base):
    __tablename__ = "lrn_concept_co_map"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    concept_id: Mapped[str] = mapped_column(ForeignKey("lrn_concepts.id"), nullable=False)
    co_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    co_code: Mapped[str] = mapped_column(String(16), nullable=False)
    relevance_weight: Mapped[float] = mapped_column(Float, default=1.0)


class LrnStudentMastery(Base):
    __tablename__ = "lrn_student_mastery"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    concept_id: Mapped[str] = mapped_column(ForeignKey("lrn_concepts.id"), index=True, nullable=False)
    mastery_score: Mapped[float] = mapped_column(Float, default=0.5)
    provenance: Mapped[str] = mapped_column(String(32), default="PREDICTED")
    attempts_count: Mapped[int] = mapped_column(Integer, default=0)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0)
    persistent_difficulty: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class LrnLearningPath(Base):
    __tablename__ = "lrn_learning_paths"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    course_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    intervention_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    target_co_id: Mapped[str] = mapped_column(String(64), nullable=False)
    target_co_code: Mapped[str] = mapped_column(String(16), default="CO3")
    diagnosed_root_concept_id: Mapped[str | None] = mapped_column(ForeignKey("lrn_concepts.id"), nullable=True)
    explanation: Mapped[str] = mapped_column(Text, default="")
    baseline_score_pct: Mapped[float] = mapped_column(Float, default=0.0)
    reassessment_score_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="DIAGNOSING")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class LrnPathStep(Base):
    __tablename__ = "lrn_path_steps"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    path_id: Mapped[str] = mapped_column(ForeignKey("lrn_learning_paths.id"), index=True, nullable=False)
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    concept_id: Mapped[str] = mapped_column(ForeignKey("lrn_concepts.id"), nullable=False)
    step_type: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(200), default="")
    target_difficulty: Mapped[str] = mapped_column(String(16), default="MEDIUM")
    status: Mapped[str] = mapped_column(String(32), default="LOCKED")
    resources_json: Mapped[list] = mapped_column(JSON, default=list)


class LrnQuizAttempt(Base):
    __tablename__ = "lrn_quiz_attempts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    path_id: Mapped[str] = mapped_column(ForeignKey("lrn_learning_paths.id"), index=True, nullable=False)
    step_id: Mapped[str] = mapped_column(ForeignKey("lrn_path_steps.id"), nullable=False)
    student_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    concept_id: Mapped[str] = mapped_column(ForeignKey("lrn_concepts.id"), nullable=False)
    attempt_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    questions_json: Mapped[list] = mapped_column(JSON, default=list)
    answers_json: Mapped[list] = mapped_column(JSON, default=list)
    score_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    difficulty_progression: Mapped[list] = mapped_column(JSON, default=list)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
