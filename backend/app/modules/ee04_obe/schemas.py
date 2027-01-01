"""Pydantic schemas for EE04 OBE scaffolding, document routing, and conversion."""

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


class DocumentUploadResponse(BaseModel):
    id: str
    course_id: str
    original_filename: str
    source_extension: str
    doc_type: str
    target_destination: str
    routing_confidence: float
    routing_reason: str
    storage_path: str
    page_count: int
    sections_count: int
    tables_count: int
    text_preview: str
    available_export_formats: list[str]
    has_images_or_diagrams: bool = False
    diagram_pages: list[int] = Field(default_factory=list)
    recommended_llm: str = "qwen"
    created_at: datetime


class DocumentSummaryDTO(BaseModel):
    id: str
    course_id: str
    original_filename: str
    source_extension: str
    doc_type: str
    target_destination: str
    routing_confidence: float
    parse_status: str
    created_at: datetime


class DocumentDetailResponse(BaseModel):
    id: str
    course_id: str
    original_filename: str
    source_extension: str
    doc_type: str
    target_destination: str
    routing_confidence: float
    routing_reason: str
    storage_path: str
    parse_status: str
    extracted_payload: dict[str, Any]
    created_at: datetime


class RawConvertRequest(BaseModel):
    title: str = "AcadIQ Document"
    target_format: Literal["txt", "md", "json", "csv", "xlsx", "pdf"]
    raw_text: str = ""
    sections: list[dict[str, str]] = Field(default_factory=list)
    tables: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CourseOutcomeDTO(BaseModel):
    id: str | None = None
    co_code: str
    statement: str
    bloom_target_level: str = "L3_APPLY"
    quality_score: float = 0.85
    quality_feedback: dict[str, Any] = Field(default_factory=dict)
    older_attainment_pct: float | None = None
    status: Literal["AI_SUGGESTED", "APPROVED", "DRAFT_LOCKED"] = "APPROVED"


class CourseOutcomesUpsertRequest(BaseModel):
    outcomes: list[CourseOutcomeDTO]


class CoPoMappingCellDTO(BaseModel):
    co_id: str
    po_id: str
    correlation_level: Literal[1, 2, 3] | None = None
    ai_suggested_level: Literal[1, 2, 3] | None = None
    ai_rationale: str = ""
    manual_reason: str = ""
    approval_status: Literal["AI_SUGGESTED", "APPROVED", "MODIFIED"] = "APPROVED"


class CoPoMatrixUpsertRequest(BaseModel):
    mappings: list[CoPoMappingCellDTO]


class CoDraftInputItem(BaseModel):
    co_code: str
    statement: str


class CoDiagnoseRequest(BaseModel):
    outcomes: list[CoDraftInputItem]


class CoSystemOneRegionDTO(BaseModel):
    criterion_id: str
    criterion_name: str
    probability: float
    criterion_score: float = 0.0
    severity: Literal["warning", "error"] = "error"
    reason: str = ""
    start: int
    end: int
    text: str


class CoSystemOneOutcomeDTO(BaseModel):
    co_code: str
    statement: str
    score: int = Field(..., ge=0, le=100)
    criteria: dict[str, float | None] = Field(default_factory=dict)
    flagged_criteria: list[str] = Field(default_factory=list)
    flagged_regions: list[CoSystemOneRegionDTO] = Field(default_factory=list)
    annotated_statement: str = ""


class CoSystemOneAnalyzeResponse(BaseModel):
    course_id: str
    model: str
    threshold: float
    region_threshold: float
    outcomes: list[CoSystemOneOutcomeDTO] = Field(default_factory=list)


class CoSettingGenerateRequest(BaseModel):
    syllabus_text: str = ""
    syllabus_doc_id: str | None = None
    doc_ids: list[str] = Field(default_factory=list)
    context_notes: list[str] = Field(default_factory=list)
    older_co_attainment: dict[str, float] = Field(default_factory=dict)
    guiding_prompt: str = ""
    current_co_draft: list[CoDraftInputItem] = Field(default_factory=list)


class CoSingleUpdateRequest(BaseModel):
    statement: str = Field(..., min_length=1)
    bloom_target_level: str | None = None


class CoSettingRefineRequest(BaseModel):
    selected_option_id: str
    nl_prompt: str = ""
    bloom_target: str | None = None
    target_co_codes: list[str] = Field(default_factory=list)
    locked_co_codes: list[str] = Field(default_factory=list)


class CoSettingTerminateRequest(BaseModel):
    selected_option_id: str
    final_status: Literal["APPROVED", "DRAFT_LOCKED"] = "APPROVED"


class CoSettingSessionResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    session_id: str
    course_id: str
    iteration: int
    status: str
    first_view_diagnostics: list[dict[str, Any]] = Field(default_factory=list)
    draft_options: list[dict[str, Any]] = Field(default_factory=list)
    model_routing: dict[str, Any] = Field(default_factory=dict)
    context_meta: dict[str, Any] = Field(default_factory=dict)


CellValueType = Literal["3", "2", "1", "NA"] | None
CellSourceType = Literal["ai", "manual", "edited"]
CourseMappingStatusType = Literal["Draft", "Submitted", "Approved", "Locked"]


class MatrixCourseOutcomeDTO(BaseModel):
    co_id: str
    co_text: str
    bloom_level: str
    db_id: str


class MatrixProgramOutcomeDTO(BaseModel):
    po_id: str
    short_name: str
    definition: str
    kind: Literal["PO", "PSO"]
    db_id: str


class MatrixCellDTO(BaseModel):
    co_id: str = ""
    co_text: str = ""
    bloom_level: str = ""
    po_id: str = ""
    value: CellValueType = None
    source: CellSourceType = "ai"
    ai_value: CellValueType = None
    rationale: str = ""
    notes: str = ""
    validation_flags: list[str] = Field(default_factory=list)


class ValidationFlagDTO(BaseModel):
    id: str
    type: Literal[
        "CO_NO_MAPPING",
        "PO_NO_CO",
        "CO_ALL_NA",
        "UNEXPLAINED_MAJOR_DISAGREEMENT",
        "MISSING_OR_DUPLICATE_ID",
    ]
    label: str
    message: str
    co_id: str | None = None
    po_id: str | None = None
    blocking: bool = True


class MatrixValidationSummaryDTO(BaseModel):
    is_valid: bool
    flags: list[ValidationFlagDTO] = Field(default_factory=list)
    cellFlags: dict[str, list[str]] = Field(default_factory=dict)


class CourseMatrixRecordDTO(BaseModel):
    course_id: str
    course_code: str
    course_title: str
    academic_year: str
    version: str
    semester: int
    department: str
    coordinator_id: str
    coordinator_name: str
    status: CourseMappingStatusType
    approved_at: str | None = None
    hod_comment: str | None = None
    cos: list[MatrixCourseOutcomeDTO]
    pos: list[MatrixProgramOutcomeDTO]
    cells: dict[str, MatrixCellDTO]
    validation: MatrixValidationSummaryDTO


class MatrixCellUpdateItem(BaseModel):
    co_id: str
    po_id: str
    value: CellValueType = None
    notes: str | None = None
    accept_ai: bool = False
    source: CellSourceType | None = None


class MatrixCellsUpdateRequest(BaseModel):
    cells: list[MatrixCellUpdateItem]
    strict_disagreement_notes: bool = False


class MatrixImportCoItem(BaseModel):
    co_id: str
    co_text: str
    bloom_level: str = "Apply"


class MatrixImportPoItem(BaseModel):
    po_id: str
    short_name: str
    definition: str = ""
    kind: Literal["PO", "PSO"] = "PO"


class MatrixImportRequest(BaseModel):
    cos: list[MatrixImportCoItem] = Field(..., min_length=1)
    pos: list[MatrixImportPoItem] = Field(default_factory=list)
    run_ai_suggest: bool = True


class MatrixAiSuggestRequest(BaseModel):
    overwrite_manual: bool = False
    context_notes: str = ""


class MatrixReturnRequest(BaseModel):
    comment: str = Field(..., min_length=1)

