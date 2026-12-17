"""Pydantic request/response schemas for EE01 Personalized Learning endpoints."""

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


class ResourceItem(BaseModel):
    title: str
    resource_type: str = "NOTE"
    url_or_ref: str = ""
    summary: str = ""
    source: str = "CURRICULUM"


class ConceptNodeDTO(BaseModel):
    id: str
    course_id: str
    name: str
    slug: str
    description: str = ""
    difficulty_base: int = 1
    learning_resources: list[ResourceItem] = Field(default_factory=list)
    co_codes: list[str] = Field(default_factory=list)
    mastery_score: float | None = None
    provenance: str | None = None


class ConceptEdgeDTO(BaseModel):
    id: str
    prerequisite_concept_id: str
    dependent_concept_id: str
    strength: int = 2


class ConceptCOLinkDTO(BaseModel):
    concept_id: str
    co_id: str
    co_code: str
    relevance_weight: float = 1.0


class ConceptGraphResponse(BaseModel):
    course_id: str
    nodes: list[ConceptNodeDTO]
    edges: list[ConceptEdgeDTO]
    co_links: list[ConceptCOLinkDTO]


class ConceptGraphUpdateRequest(BaseModel):
    nodes: list[ConceptNodeDTO]
    edges: list[ConceptEdgeDTO]
    co_links: list[ConceptCOLinkDTO] = Field(default_factory=list)


class ConceptGraphGenerateRequest(BaseModel):
    syllabus_text: str


class MasteryItemDTO(BaseModel):
    concept_id: str
    concept_name: str
    slug: str
    co_codes: list[str] = Field(default_factory=list)
    mastery_score: float
    provenance: str
    attempts_count: int
    consecutive_failures: int
    persistent_difficulty: bool


class PathStepDTO(BaseModel):
    id: str
    step_order: int
    concept_id: str
    concept_name: str
    step_type: Literal["DIAGNOSTIC", "CONCEPT_REVIEW", "ADAPTIVE_PRACTICE", "REASSESSMENT"]
    title: str
    target_difficulty: Literal["EASY", "MEDIUM", "HARD"]
    status: Literal["LOCKED", "ACTIVE", "DONE"]
    resources: list[ResourceItem] = Field(default_factory=list)


class LearningPathResponse(BaseModel):
    id: str
    student_id: str
    course_id: str
    intervention_id: str | None = None
    target_co_id: str
    target_co_code: str
    diagnosed_root_concept_id: str | None = None
    diagnosed_root_concept_name: str | None = None
    explanation: str
    baseline_score_pct: float
    reassessment_score_pct: float | None = None
    status: str
    created_at: datetime
    steps: list[PathStepDTO]


class StudentDashboardResponse(BaseModel):
    student_id: str
    course_id: str
    average_mastery: float
    weak_concepts_count: int
    persistent_difficulty_count: int
    mastery_items: list[MasteryItemDTO]
    learning_paths: list[LearningPathResponse]


class GeneratePathRequest(BaseModel):
    student_id: str
    course_id: str
    target_co_id: str
    target_co_code: str = "CO3"
    intervention_id: str | None = None
    suspected_weak_concepts: list[str] = Field(default_factory=list)
    baseline_score_pct: float = 32.5


class QuizQuestionPublicDTO(BaseModel):
    question_id: str
    concept_id: str
    concept_name: str
    difficulty: Literal["EASY", "MEDIUM", "HARD"]
    bloom_level: str
    prompt: str
    options: list[str]
    hint: str


class QuizStartResponse(BaseModel):
    attempt_id: str
    path_id: str
    step_id: str
    attempt_mode: str
    initial_difficulty: str
    questions: list[QuizQuestionPublicDTO]


class QuizAnswerItem(BaseModel):
    question_id: str
    selected_index: int


class QuizSubmitRequest(BaseModel):
    answers: list[QuizAnswerItem]


class QuestionFeedbackDTO(BaseModel):
    question_id: str
    concept_name: str
    difficulty: str
    is_correct: bool
    selected_index: int
    correct_index: int
    explanation: str


class QuizSubmitResponse(BaseModel):
    attempt_id: str
    path_id: str
    step_id: str
    attempt_mode: str
    score_pct: float
    difficulty_progression: list[str]
    diagnosed_root_concept_name: str | None = None
    improvement_delta_pct: float | None = None
    persistent_difficulty_flagged: bool = False
    path_status: str
    feedback: list[QuestionFeedbackDTO]


class PersistentDifficultyItemDTO(BaseModel):
    student_id: str
    student_name: str
    concept_id: str
    concept_name: str
    mastery_score: float
    attempts_count: int
    consecutive_failures: int
