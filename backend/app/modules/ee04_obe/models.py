"""EE04 database models (obe_*) owned by OBE & CO-PO-PSO Analytics."""

from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ObeAttainmentConfig(Base):
    __tablename__ = "obe_attainment_configs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    institution_id: Mapped[str] = mapped_column(ForeignKey("core_institutions.id"), nullable=False)
    direct_weight: Mapped[float] = mapped_column(Float, default=0.80)
    indirect_weight: Mapped[float] = mapped_column(Float, default=0.20)
    student_target_pct: Mapped[float] = mapped_column(Float, default=60.0)
    level_thresholds_json: Mapped[dict] = mapped_column(
        JSON, default=lambda: {"level_1": 50.0, "level_2": 60.0, "level_3": 70.0}
    )
    po_formula_type: Mapped[str] = mapped_column(String(64), default="WEIGHTED_AVERAGE")


class ObeCourseOutcome(Base):
    __tablename__ = "obe_course_outcomes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("core_courses.id"), index=True, nullable=False)
    co_code: Mapped[str] = mapped_column(String(16), nullable=False)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    bloom_target_level: Mapped[str] = mapped_column(String(32), default="L3_APPLY")
    quality_score: Mapped[float] = mapped_column(Float, default=0.8)
    quality_feedback: Mapped[dict] = mapped_column(JSON, default=dict)
    older_attainment_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="AI_SUGGESTED")


class ObeCoDraftSession(Base):
    __tablename__ = "obe_co_draft_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("core_courses.id"), index=True, nullable=False)
    iteration: Mapped[int] = mapped_column(Integer, default=1)
    inputs_snapshot_json: Mapped[dict] = mapped_column(JSON, default=dict)
    draft_options_json: Mapped[list] = mapped_column(JSON, default=list)
    revision_history_json: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ObeCoPoMapping(Base):
    __tablename__ = "obe_co_po_mappings"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    co_id: Mapped[str] = mapped_column(ForeignKey("obe_course_outcomes.id"), index=True, nullable=False)
    po_id: Mapped[str] = mapped_column(ForeignKey("core_program_outcomes.id"), index=True, nullable=False)
    correlation_level: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1, 2, 3, 0 (NA) or None
    ai_suggested_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(16), default="ai")  # ai | manual | edited
    ai_rationale: Mapped[str] = mapped_column(Text, default="")
    manual_reason: Mapped[str] = mapped_column(Text, default="")
    validation_flags: Mapped[list] = mapped_column(JSON, default=list)
    approval_status: Mapped[str] = mapped_column(String(32), default="AI_SUGGESTED")
    approved_by: Mapped[str | None] = mapped_column(String(64), nullable=True)


class ObeDocument(Base):
    __tablename__ = "obe_documents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("core_courses.id"), index=True, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    source_extension: Mapped[str] = mapped_column(String(16), nullable=False)
    doc_type: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    target_destination: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    routing_confidence: Mapped[float] = mapped_column(Float, default=1.0)
    routing_reason: Mapped[str] = mapped_column(Text, default="")
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    parse_status: Mapped[str] = mapped_column(String(32), default="PARSED")
    extracted_payload: Mapped[dict] = mapped_column(JSON, default=dict)
    uploaded_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ObeLessonPlan(Base):
    __tablename__ = "obe_lesson_plans"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("core_courses.id"), index=True, nullable=False)
    co_id: Mapped[str] = mapped_column(ForeignKey("obe_course_outcomes.id"), index=True, nullable=False)
    faculty_id: Mapped[str] = mapped_column(ForeignKey("core_users.id"), nullable=False)
    lecture_no: Mapped[int] = mapped_column(Integer, default=1)
    topic: Mapped[str] = mapped_column(String(240), nullable=False)
    materials_json: Mapped[list] = mapped_column(JSON, default=list)
    delivery_status: Mapped[str] = mapped_column(String(32), default="PLANNED")


class ObeAssessment(Base):
    __tablename__ = "obe_assessments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("core_courses.id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    assessment_type: Mapped[str] = mapped_column(String(16), default="DIRECT")
    max_marks: Mapped[float] = mapped_column(Float, default=30.0)
    weightage: Mapped[float] = mapped_column(Float, default=1.0)
    conducted_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ObeQuestion(Base):
    __tablename__ = "obe_questions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    assessment_id: Mapped[str] = mapped_column(ForeignKey("obe_assessments.id"), index=True, nullable=False)
    q_number: Mapped[str] = mapped_column(String(16), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    max_marks: Mapped[float] = mapped_column(Float, default=5.0)
    ai_bloom_level: Mapped[str] = mapped_column(String(32), default="L2_UNDERSTAND")
    approved_bloom_level: Mapped[str | None] = mapped_column(String(32), nullable=True)
    concept_tags: Mapped[list] = mapped_column(JSON, default=list)


class ObeQuestionCoMapping(Base):
    __tablename__ = "obe_question_co_mappings"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    question_id: Mapped[str] = mapped_column(ForeignKey("obe_questions.id"), index=True, nullable=False)
    co_id: Mapped[str] = mapped_column(ForeignKey("obe_course_outcomes.id"), index=True, nullable=False)
    weight: Mapped[float] = mapped_column(Float, default=1.0)
    ai_confidence: Mapped[float] = mapped_column(Float, default=0.8)
    ai_rationale: Mapped[str] = mapped_column(Text, default="")
    approval_status: Mapped[str] = mapped_column(String(32), default="AI_SUGGESTED")


class ObeStudentQuestionMark(Base):
    __tablename__ = "obe_student_question_marks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    question_id: Mapped[str] = mapped_column(ForeignKey("obe_questions.id"), index=True, nullable=False)
    student_id: Mapped[str] = mapped_column(ForeignKey("core_users.id"), index=True, nullable=False)
    marks_obtained: Mapped[float] = mapped_column(Float, default=0.0)
    is_absent: Mapped[bool] = mapped_column(Boolean, default=False)


class ObeAttainmentSnapshot(Base):
    __tablename__ = "obe_attainment_snapshots"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("core_courses.id"), index=True, nullable=False)
    config_id: Mapped[str] = mapped_column(ForeignKey("obe_attainment_configs.id"), nullable=False)
    co_attainment_json: Mapped[dict] = mapped_column(JSON, default=dict)
    po_attainment_json: Mapped[dict] = mapped_column(JSON, default=dict)
    weak_cos_json: Mapped[list] = mapped_column(JSON, default=list)
    coverage_gaps_json: Mapped[list] = mapped_column(JSON, default=list)
    is_official: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ObeCqiLog(Base):
    __tablename__ = "obe_cqi_logs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("core_courses.id"), index=True, nullable=False)
    co_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_module: Mapped[str] = mapped_column(String(16), default="EE01")
    action_summary: Mapped[str] = mapped_column(Text, nullable=False)
    participants_count: Mapped[int] = mapped_column(Integer, default=1)
    avg_pre_score: Mapped[float] = mapped_column(Float, default=0.0)
    avg_post_score: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ObeCqiActionPlan(Base):
    __tablename__ = "obe_cqi_action_plans"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("core_courses.id"), index=True, nullable=False)
    co_id: Mapped[str] = mapped_column(ForeignKey("obe_course_outcomes.id"), nullable=False)
    drafted_by_hod_id: Mapped[str] = mapped_column(ForeignKey("core_users.id"), nullable=False)
    coordinator_id: Mapped[str] = mapped_column(ForeignKey("core_users.id"), nullable=False)
    weakness_summary: Mapped[str] = mapped_column(Text, default="")
    planned_actions: Mapped[str] = mapped_column(Text, default="")
    target_semester: Mapped[str] = mapped_column(String(32), default="Spring 2027")
    iqac_audit_status: Mapped[str] = mapped_column(String(32), default="DRAFT")
