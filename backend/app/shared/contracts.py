"""Frozen cross-module DTOs, enums, and domain event contracts (see CONTRACTS.md)."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class UserRole(str, Enum):
    ADMIN = "ADMIN"
    FACULTY = "FACULTY"
    HOD = "HOD"
    IQAC = "IQAC"
    STUDENT = "STUDENT"


class DataProvenance(str, Enum):
    OBSERVED = "OBSERVED"
    AI_SUGGESTED = "AI_SUGGESTED"
    APPROVED = "APPROVED"
    PREDICTED = "PREDICTED"


class ApprovalStatus(str, Enum):
    AI_SUGGESTED = "AI_SUGGESTED"
    APPROVED = "APPROVED"
    MODIFIED = "MODIFIED"
    REJECTED = "REJECTED"


class RiskTier(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class WeakCourseCO(BaseModel):
    co_id: str
    co_code: str
    class_attainment_level: float
    target_level: float


class StudentCOScoreDTO(BaseModel):
    student_id: str
    co_id: str
    co_code: str
    obtained_marks: float
    max_marks: float
    score_pct: float
    bloom_breakdown: dict[str, float] = Field(default_factory=dict)
    concept_tags: list[str] = Field(default_factory=list)


class AssessmentProcessedEvent(BaseModel):
    event_type: str = "AssessmentProcessed"
    version: str = "1.0"
    course_id: str
    assessment_id: str
    assessment_name: str
    conducted_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    weak_course_cos: list[WeakCourseCO] = Field(default_factory=list)
    student_co_scores: list[StudentCOScoreDTO] = Field(default_factory=list)


class RiskContextDTO(BaseModel):
    risk_tier: RiskTier
    risk_score: float
    confidence: float
    evidence_summary: list[str] = Field(default_factory=list)


class InterventionAssignedEvent(BaseModel):
    event_type: str = "InterventionAssigned"
    version: str = "1.0"
    intervention_id: str
    student_id: str
    course_id: str
    risk_context: RiskContextDTO
    target_co_ids: list[str] = Field(default_factory=list)
    suspected_weak_concepts: list[str] = Field(default_factory=list)
    baseline_score_pct: float = 0.0


class DiagnosedRootConceptDTO(BaseModel):
    concept_id: str
    name: str
    initial_mastery: float
    post_mastery: float


class ReassessmentCompletedEvent(BaseModel):
    event_type: str = "ReassessmentCompleted"
    version: str = "1.0"
    intervention_id: str | None = None
    student_id: str
    course_id: str
    target_co_id: str
    diagnosed_root_concept: DiagnosedRootConceptDTO | None = None
    reassessment_score_pct: float
    baseline_score_pct: float
    improvement_delta_pct: float
    persistent_difficulty_flagged: bool = False
    completed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PersistentDifficultyEscalatedEvent(BaseModel):
    event_type: str = "PersistentDifficultyEscalated"
    version: str = "1.0"
    student_id: str
    course_id: str
    intervention_id: str | None = None
    concept_id: str
    concept_name: str
    attempts_count: int
    current_mastery: float
    escalated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorEnvelope(BaseModel):
    error: ErrorDetail
