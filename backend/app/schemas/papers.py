"""Pydantic models. Field names match app/paper-studio/types.ts exactly."""

from __future__ import annotations

from typing import Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

QuestionSource = Literal["uploaded", "bank", "modified", "new"]
WrittenBy = Literal["qwen-finetuned", "qwen", "gemini"]
FlagKind = Literal[
    "missing", "skippable", "below_minimum", "too_light",
    "too_heavy", "blooms_too_low", "single_question",
]


class _Model(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


# ---------- course (read only, owned by feature 1) ----------
class CourseOutcome(_Model):
    co_id: str
    statement: str
    blooms_level: int = Field(ge=1, le=6)
    topics: list[str]


class CourseVersion(_Model):
    id: str = Field(alias="_id")
    course_code: str
    course_title: str
    status: Literal["approved", "draft"]
    outcomes: list[CourseOutcome]


# ---------- paper ----------
class MarkingPoint(_Model):
    point: str
    marks: float = Field(ge=0)


class JustificationCard(_Model):
    reason: str
    marking_scheme: list[MarkingPoint]
    model_answer: str


class Question(_Model):
    text: Optional[str] = None
    marks: int
    co_id: Optional[str] = None
    blooms_level: Optional[int] = Field(default=None, ge=1, le=6)
    tags_confirmed: bool = False
    source: Optional[QuestionSource] = None
    card: Optional[JustificationCard] = None
    image_data_url: Optional[str] = None
    solver_summary: Optional[str] = None


class CoTested(_Model):
    co_id: str
    min_marks: int = Field(ge=0)


class SectionGroup(_Model):
    """One question with sub-parts (attempt None: all answered together),
    or a choice group such as an OR pair (attempt = children a student answers)."""
    label: str
    attempt: Optional[int] = Field(default=None, ge=1)
    children: list["SectionChild"]


SectionChild = Union[str, SectionGroup]


class PaperSection(_Model):
    name: str
    attempt: int = Field(ge=1)
    children: list[SectionChild]


SectionGroup.model_rebuild()


class AcceptedFlag(_Model):
    co_id: str
    flag: FlagKind
    reason: str
    # Which one-tap reason was picked (app/core/flag_reasons.py), or "other"
    # for typed text. Optional so older saved papers still load.
    reason_code: Optional[str] = None


class Paper(_Model):
    id: str = Field(alias="_id")
    course_version_id: str
    status: Literal["draft", "final"] = "draft"
    total_marks: int
    cos_tested: list[CoTested]
    sections: list[PaperSection]
    questions: dict[str, Question]
    accepted_flags: list[AcceptedFlag] = []


# ---------- coverage ----------
class CoverageFlag(_Model):
    flag: FlagKind
    example_questions: Optional[list[str]] = None


class CoCoverage(_Model):
    co_id: str
    marks: int
    share: float
    question_ids: list[str]
    blooms_levels: list[int]
    lowest_marks: int
    flags: list[CoverageFlag]


class CoverageReportData(_Model):
    printed_marks: int
    cos: list[CoCoverage]


# ---------- request bodies ----------
class SetupSectionInput(_Model):
    name: str
    attempt: int
    question_count: int = Field(ge=1, le=50)
    # Marks per question: either a single number, or sub-part marks such as [3, 2].
    marks_per_question: Optional[int] = Field(default=None, ge=1, le=100)
    parts: Optional[list[int]] = Field(default=None, min_length=1, max_length=8)
    # OR pairs: questions are paired (Q1 OR Q2) and a student answers one per pair.
    or_pairs: bool = False


class SetupInput(_Model):
    total_marks: int = Field(ge=1)
    cos_tested: list[CoTested]
    sections: list[SetupSectionInput] = Field(min_length=1)


class SwitchCourseInput(_Model):
    course_version_id: str = Field(min_length=1)


class ConfirmedTag(_Model):
    id: str
    text: str
    marks: int = Field(ge=1)
    co_id: str
    blooms_level: int = Field(ge=1, le=6)


class ConfirmTagsInput(_Model):
    tags: list[ConfirmedTag]


class QuestionPatch(_Model):
    text: Optional[str] = None
    marks: Optional[int] = Field(default=None, ge=1)
    co_id: Optional[str] = None
    blooms_level: Optional[int] = Field(default=None, ge=1, le=6)
    source: Optional[QuestionSource] = None
    card: Optional[JustificationCard] = None
    image_data_url: Optional[str] = None
    solver_summary: Optional[str] = None


class UpdateQuestionInput(_Model):
    question_id: str
    patch: Optional[QuestionPatch]  # null = empty the slot


# ---------- step 2 and step 5 ----------
class SuggestedQuestion(_Model):
    id: str
    text: str
    marks: int
    suggested_cos: list[str]
    suggested_blooms: int


class OptionsRequest(_Model):
    paper_id: str
    co_id: str
    marks: int = Field(ge=1)
    rejected: list[str] = []
    teacher_prompt: str = ""
    regenerate: bool = False
    # Bloom's level to write at. Empty = the CO's own level. Any CO can be
    # tested at any level (e.g. CO3 at L2 for a short question, L4 for a long one).
    blooms_level: Optional[int] = Field(default=None, ge=1, le=6)


class AlignRequest(_Model):
    paper_id: str
    co_id: str
    marks: int = Field(ge=1)
    book_question: str = Field(min_length=5)


class QuestionOption(_Model):
    option_id: str
    source: QuestionSource
    bank_question_id: Optional[str] = None
    text: str
    marks: int
    co_id: str
    blooms_level: int
    written_by: WrittenBy
    card: Optional[JustificationCard] = None
    warnings: list[str] = []
    image_data_url: Optional[str] = None
    solver_summary: Optional[str] = None


class DiagramQuestionRequest(_Model):
    paper_id: str
    co_id: str
    marks: int = Field(ge=1)
    blooms_level: Optional[int] = Field(default=None, ge=1, le=6)
    mode: Literal["describe", "upload"] = "describe"
    description: str = Field(min_length=4, max_length=2000)
    uploaded_image_data_url: Optional[str] = None


# ---------- question assistant (Build paper side panel) ----------
class AssistTurn(_Model):
    instruction: str
    text: str  # the version the assistant wrote for that instruction


class AssistRequest(_Model):
    paper_id: str
    text: str = Field(min_length=5, max_length=2000)  # the question as it stands now
    instruction: str = Field(min_length=2, max_length=500)  # e.g. "make it concise"
    co_id: Optional[str] = None
    marks: Optional[int] = Field(default=None, ge=1)
    blooms_level: Optional[int] = Field(default=None, ge=1, le=6)
    history: list[AssistTurn] = []  # earlier turns on this question, oldest first


class AssistResult(_Model):
    text: str
    suggested_blooms: int
    warnings: list[str] = []
    written_by: WrittenBy
