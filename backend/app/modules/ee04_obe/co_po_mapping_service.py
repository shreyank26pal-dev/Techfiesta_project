"""1.2 CO-PO/PSO Mapping service aligned with guru-ui CourseMatrixRecord and validation rules."""

from datetime import date
import re
from typing import Any
from uuid import uuid4

from fastapi import HTTPException, status
from pydantic import BaseModel
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.orm import Session

from app.core.models import CoreCourse, CoreProgramOutcome
from app.modules.ee04_obe.models import ObeCoPoMapping, ObeCourseOutcome
from app.modules.ee04_obe.schemas import (
    CellValueType,
    CourseMatrixRecordDTO,
    MatrixCellDTO,
    MatrixCellUpdateItem,
    MatrixCourseOutcomeDTO,
    MatrixProgramOutcomeDTO,
    MatrixValidationSummaryDTO,
    ValidationFlagDTO,
)
from app.shared.doc_converter import convert_to_target_format
from app.shared.llm_client import llm_client

BLOOM_DISPLAY_MAP = {
    "L1_REMEMBER": "Remember",
    "L2_UNDERSTAND": "Understand",
    "L3_APPLY": "Apply",
    "L4_ANALYZE": "Analyze",
    "L5_EVALUATE": "Evaluate",
    "L6_CREATE": "Create",
}

EDITABLE_STATUSES = {"Draft"}


def db_int_to_cell_value(val: int | None) -> CellValueType:
    """Convert stored integer correlation (1, 2, 3, 0=NA, None) to frontend CellValue."""
    if val is None:
        return None
    if val == 0:
        return "NA"
    if val in (1, 2, 3):
        return str(val)  # type: ignore[return-value]
    return None


def cell_value_to_db_int(val: CellValueType) -> int | None:
    """Convert frontend CellValue ('1'|'2'|'3'|'NA'|None) to DB integer."""
    if val is None:
        return None
    if val == "NA":
        return 0
    return int(val)


def _cell_numeric(val: CellValueType) -> int:
    if val is None or val == "NA":
        return 0
    return int(val)


def compute_disagreement_gap(next_val: CellValueType, ai_val: CellValueType) -> tuple[bool, int, str]:
    """Mirror computeDisagreementGap from guru-ui/app/co-po-mapping/types.ts."""
    if ai_val is None or next_val == ai_val:
        return False, 0, "none"
    delta = abs(_cell_numeric(next_val) - _cell_numeric(ai_val))
    becomes_na_flip = (next_val == "NA" and ai_val != "NA") or (
        ai_val == "NA" and next_val not in (None, "NA")
    )
    if delta >= 2 or becomes_na_flip:
        return True, delta, "major"
    if delta == 1:
        return True, delta, "minor"
    return False, 0, "none"


def _co_sort_key(code: str) -> tuple[int, str]:
    m = re.search(r"(\d+)", code)
    return (int(m.group(1)) if m else 999, code)


def _po_sort_key(po: CoreProgramOutcome) -> tuple[int, int, str]:
    kind_order = 0 if po.po_type == "PO" else 1
    m = re.search(r"(\d+)", po.code)
    return (kind_order, int(m.group(1)) if m else 999, po.code)


def _load_course_or_404(db: Session, course_id: str) -> CoreCourse:
    course = db.query(CoreCourse).filter(CoreCourse.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "COURSE_NOT_FOUND", "message": f"Course '{course_id}' not found.", "details": {}}},
        )
    return course


def _load_course_cos_and_pos(
    db: Session, course: CoreCourse
) -> tuple[list[ObeCourseOutcome], list[CoreProgramOutcome]]:
    cos = sorted(
        db.query(ObeCourseOutcome).filter(ObeCourseOutcome.course_id == course.id).all(),
        key=lambda c: _co_sort_key(c.co_code),
    )
    pos = sorted(
        db.query(CoreProgramOutcome).filter(CoreProgramOutcome.program_id == course.program_id).all(),
        key=_po_sort_key,
    )
    return cos, pos


FLAG_TYPE_LABELS = {
    "CO_NO_MAPPING": "CO with no mapping",
    "PO_NO_CO": "PO/PSO with no CO mapped",
    "CO_ALL_NA": "CO that is all N/A",
    "UNEXPLAINED_MAJOR_DISAGREEMENT": "Unexplained major disagreement",
    "MISSING_OR_DUPLICATE_ID": "Missing or duplicate IDs",
}


def validate_course_matrix(
    cos: list[MatrixCourseOutcomeDTO],
    pos: list[MatrixProgramOutcomeDTO],
    cells: dict[str, MatrixCellDTO],
) -> MatrixValidationSummaryDTO:
    """Run all 5 blocking NBA checks matching guru-ui/app/co-po-mapping/validation.ts."""
    flags: list[ValidationFlagDTO] = []
    cell_flags: dict[str, list[str]] = {}

    def push_cell_flag(key: str, reason: str) -> None:
        cell_flags.setdefault(key, []).append(reason)
        if key in cells:
            cells[key].validation_flags.append(reason)

    seen_co_ids: set[str] = set()
    for idx, co in enumerate(cos):
        trimmed = co.co_id.strip()
        if not trimmed:
            flags.append(
                ValidationFlagDTO(
                    id=f"missing-co-{idx}",
                    type="MISSING_OR_DUPLICATE_ID",
                    label=FLAG_TYPE_LABELS["MISSING_OR_DUPLICATE_ID"],
                    message=f"Row {idx + 1} is missing a CO identifier.",
                    co_id=co.co_id,
                    blocking=True,
                )
            )
        elif trimmed in seen_co_ids:
            flags.append(
                ValidationFlagDTO(
                    id=f"dup-co-{trimmed}-{idx}",
                    type="MISSING_OR_DUPLICATE_ID",
                    label=FLAG_TYPE_LABELS["MISSING_OR_DUPLICATE_ID"],
                    message=f'Duplicate outcome identifier "{trimmed}" found in course outcomes.',
                    co_id=trimmed,
                    blocking=True,
                )
            )
        seen_co_ids.add(trimmed)

    seen_po_ids: set[str] = set()
    for idx, po in enumerate(pos):
        trimmed = po.po_id.strip()
        if not trimmed:
            flags.append(
                ValidationFlagDTO(
                    id=f"missing-po-{idx}",
                    type="MISSING_OR_DUPLICATE_ID",
                    label=FLAG_TYPE_LABELS["MISSING_OR_DUPLICATE_ID"],
                    message=f"Column {idx + 1} is missing a PO/PSO identifier.",
                    po_id=po.po_id,
                    blocking=True,
                )
            )
        elif trimmed in seen_po_ids:
            flags.append(
                ValidationFlagDTO(
                    id=f"dup-po-{trimmed}-{idx}",
                    type="MISSING_OR_DUPLICATE_ID",
                    label=FLAG_TYPE_LABELS["MISSING_OR_DUPLICATE_ID"],
                    message=f'Duplicate outcome identifier "{trimmed}" found in PO/PSO columns.',
                    po_id=trimmed,
                    blocking=True,
                )
            )
        seen_po_ids.add(trimmed)

    for co in cos:
        if not co.co_id.strip() or not pos:
            continue
        row_keys = [f"{co.co_id}::{po.po_id}" for po in pos]
        populated = [cells[k].value for k in row_keys if k in cells and cells[k].value is not None]
        if len(populated) == 0:
            msg = f"{co.co_id} has no mapped values across any PO or PSO."
            flags.append(
                ValidationFlagDTO(
                    id=f"co-empty-{co.co_id}",
                    type="CO_NO_MAPPING",
                    label=FLAG_TYPE_LABELS["CO_NO_MAPPING"],
                    message=msg,
                    co_id=co.co_id,
                    po_id=pos[0].po_id,
                    blocking=True,
                )
            )
            push_cell_flag(f"{co.co_id}::{pos[0].po_id}", msg)
        elif all(v == "NA" for v in populated):
            msg = f"{co.co_id} is marked N/A across every PO and PSO."
            flags.append(
                ValidationFlagDTO(
                    id=f"co-all-na-{co.co_id}",
                    type="CO_ALL_NA",
                    label=FLAG_TYPE_LABELS["CO_ALL_NA"],
                    message=msg,
                    co_id=co.co_id,
                    po_id=pos[0].po_id,
                    blocking=True,
                )
            )
            push_cell_flag(f"{co.co_id}::{pos[0].po_id}", msg)

    for po in pos:
        if not po.po_id.strip() or not cos:
            continue
        col_keys = [f"{co.co_id}::{po.po_id}" for co in cos]
        has_numeric = any(k in cells and cells[k].value in ("1", "2", "3") for k in col_keys)
        if not has_numeric:
            msg = f"No CO maps to {po.po_id} ({po.short_name})."
            flags.append(
                ValidationFlagDTO(
                    id=f"po-unmapped-{po.po_id}",
                    type="PO_NO_CO",
                    label=FLAG_TYPE_LABELS["PO_NO_CO"],
                    message=msg,
                    co_id=cos[0].co_id,
                    po_id=po.po_id,
                    blocking=True,
                )
            )
            push_cell_flag(f"{cos[0].co_id}::{po.po_id}", msg)

    for co in cos:
        for po in pos:
            k = f"{co.co_id}::{po.po_id}"
            cell = cells.get(k)
            if not cell or cell.value is None:
                continue
            differs, _, severity = compute_disagreement_gap(cell.value, cell.ai_value)
            if cell.source == "edited" and differs and severity == "major" and not cell.notes.strip():
                msg = (
                    f"{co.co_id} × {po.po_id} differs from suggested value "
                    f"({cell.ai_value} → {cell.value}) without faculty notes."
                )
                flags.append(
                    ValidationFlagDTO(
                        id=f"major-diff-{co.co_id}-{po.po_id}",
                        type="UNEXPLAINED_MAJOR_DISAGREEMENT",
                        label=FLAG_TYPE_LABELS["UNEXPLAINED_MAJOR_DISAGREEMENT"],
                        message=msg,
                        co_id=co.co_id,
                        po_id=po.po_id,
                        blocking=True,
                    )
                )
                push_cell_flag(k, msg)

    return MatrixValidationSummaryDTO(
        is_valid=len(flags) == 0,
        flags=flags,
        cellFlags=cell_flags,
    )


def serialize_course_matrix(db: Session, course_id: str) -> CourseMatrixRecordDTO:
    """Build complete CourseMatrixRecordDTO for guru-ui 1.2 workspace."""
    course = _load_course_or_404(db, course_id)
    co_rows, po_rows = _load_course_cos_and_pos(db, course)

    co_dtos = [
        MatrixCourseOutcomeDTO(
            co_id=co.co_code,
            co_text=co.statement,
            bloom_level=BLOOM_DISPLAY_MAP.get(co.bloom_target_level, co.bloom_target_level),
            db_id=co.id,
        )
        for co in co_rows
    ]
    po_dtos = [
        MatrixProgramOutcomeDTO(
            po_id=po.code,
            short_name=po.title,
            definition=po.description,
            kind="PSO" if po.po_type.upper() == "PSO" else "PO",
            db_id=po.id,
        )
        for po in po_rows
    ]

    co_by_id = {co.db_id: co for co in co_dtos}
    po_by_id = {po.db_id: po for po in po_dtos}

    cells: dict[str, MatrixCellDTO] = {}
    if co_rows:
        mappings = db.query(ObeCoPoMapping).filter(ObeCoPoMapping.co_id.in_([c.id for c in co_rows])).all()
        for m in mappings:
            co_dto = co_by_id.get(m.co_id)
            po_dto = po_by_id.get(m.po_id)
            if not co_dto or not po_dto:
                continue
            key = f"{co_dto.co_id}::{po_dto.po_id}"
            cells[key] = MatrixCellDTO(
                co_id=co_dto.co_id,
                co_text=co_dto.co_text,
                bloom_level=co_dto.bloom_level,
                po_id=po_dto.po_id,
                value=db_int_to_cell_value(m.correlation_level),
                source=(m.source if m.source in ("ai", "manual", "edited") else "ai"),  # type: ignore[arg-type]
                ai_value=db_int_to_cell_value(m.ai_suggested_level),
                rationale=m.ai_rationale or "",
                notes=m.manual_reason or "",
                validation_flags=[],
            )

    # Ensure every grid key exists cleanly so UI gets consistent cells dictionary
    for co in co_dtos:
        for po in po_dtos:
            key = f"{co.co_id}::{po.po_id}"
            if key not in cells:
                cells[key] = MatrixCellDTO(
                    co_id=co.co_id,
                    co_text=co.co_text,
                    bloom_level=co.bloom_level,
                    po_id=po.po_id,
                )

    validation = validate_course_matrix(co_dtos, po_dtos, cells)

    status_val = course.mapping_status if course.mapping_status in ("Draft", "Submitted", "Approved", "Locked") else "Draft"
    return CourseMatrixRecordDTO(
        course_id=course.id,
        course_code=course.code,
        course_title=course.title,
        academic_year=course.academic_year,
        version=course.version or "v1.0",
        semester=course.semester,
        department=course.department_name or "Computer Engineering",
        coordinator_id=course.coordinator_id or "fac-101",
        coordinator_name=course.coordinator_name or "Dr. Ananya Kulkarni",
        status=status_val,  # type: ignore[arg-type]
        approved_at=course.approved_at,
        hod_comment=course.hod_comment,
        cos=co_dtos,
        pos=po_dtos,
        cells=cells,
        validation=validation,
    )


def list_course_matrices(db: Session, academic_year: str | None = None) -> list[CourseMatrixRecordDTO]:
    """List CO-PO matrix courses, preferring seeded 1.2 courses (plus any custom ones)."""
    q = db.query(CoreCourse)
    if academic_year:
        q = q.filter(CoreCourse.academic_year == academic_year)
    courses = sorted(q.all(), key=lambda c: (c.academic_year != "2026-27", c.id))
    return [serialize_course_matrix(db, c.id) for c in courses]


def _resolve_co(co_rows: list[ObeCourseOutcome], identifier: str) -> ObeCourseOutcome | None:
    ident_up = identifier.strip().upper()
    for c in co_rows:
        if c.id == identifier or c.co_code.upper() == ident_up:
            return c
    return None


def _resolve_po(po_rows: list[CoreProgramOutcome], identifier: str) -> CoreProgramOutcome | None:
    ident_up = identifier.strip().upper()
    for p in po_rows:
        if p.id == identifier or p.code.upper() == ident_up:
            return p
    return None


def update_matrix_cells(
    db: Session,
    course_id: str,
    updates: list[MatrixCellUpdateItem],
    actor_id: str,
    strict_disagreement_notes: bool = False,
) -> CourseMatrixRecordDTO:
    """Apply cell edits, notes-only updates, or AI acceptance on Draft matrices.

    Supports immediate table-first cell saving (guru-ui redesign): major disagreements
    without notes are saved and surfaced as UNEXPLAINED_MAJOR_DISAGREEMENT flags that
    block Draft -> Submitted unless strict_disagreement_notes=True is requested.
    """
    course = _load_course_or_404(db, course_id)
    if course.mapping_status not in EDITABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "MATRIX_READ_ONLY",
                    "message": f"Course matrix is '{course.mapping_status}' and cannot be edited unless returned to Draft.",
                    "details": {"status": course.mapping_status},
                }
            },
        )

    co_rows, po_rows = _load_course_cos_and_pos(db, course)

    for item in updates:
        co = _resolve_co(co_rows, item.co_id)
        po = _resolve_po(po_rows, item.po_id)
        if not co or not po:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "error": {
                        "code": "CELL_OUTCOME_NOT_FOUND",
                        "message": f"Could not resolve CO '{item.co_id}' or PO '{item.po_id}' for course '{course_id}'.",
                        "details": {},
                    }
                },
            )

        existing = (
            db.query(ObeCoPoMapping)
            .filter(ObeCoPoMapping.co_id == co.id, ObeCoPoMapping.po_id == po.id)
            .first()
        )
        ai_val = db_int_to_cell_value(existing.ai_suggested_level) if existing else None
        existing_val = db_int_to_cell_value(existing.correlation_level) if existing else None
        has_value_field = "value" in item.model_fields_set

        if item.accept_ai:
            if ai_val is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={
                        "error": {
                            "code": "NO_AI_SUGGESTION",
                            "message": f"No AI suggestion exists yet for {co.co_code}::{po.code}.",
                            "details": {},
                        }
                    },
                )
            next_val = ai_val
            next_source = item.source or "ai"
            next_notes = item.notes if item.notes is not None else (existing.manual_reason if existing else "")
            next_status = "APPROVED"
        elif not has_value_field and item.notes is not None:
            # Notes-only blur save from RationalePanel
            next_val = existing_val
            next_notes = item.notes
            next_source = item.source or (existing.source if existing else "manual")
            next_status = existing.approval_status if existing else "APPROVED"
        else:
            next_val = item.value
            next_notes = item.notes if item.notes is not None else (existing.manual_reason if existing else "")
            differs, _, severity = compute_disagreement_gap(next_val, ai_val)
            if strict_disagreement_notes and differs and not next_notes.strip():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={
                        "error": {
                            "code": "DISAGREEMENT_NOTE_REQUIRED",
                            "message": (
                                f"Disagreement reason required when overriding AI suggestion "
                                f"({ai_val} -> {next_val}) on {co.co_code} -> {po.code}."
                            ),
                            "details": {"co_id": co.co_code, "po_id": po.code, "severity": severity},
                        }
                    },
                )
            if item.source:
                next_source = item.source
                next_status = "MODIFIED" if next_source == "edited" else "APPROVED"
            elif ai_val is None:
                next_source = "manual"
                next_status = "APPROVED"
            elif next_val == ai_val:
                next_source = "ai"
                next_status = "APPROVED"
            else:
                next_source = "edited"
                next_status = "MODIFIED"

        db_val = cell_value_to_db_int(next_val)
        if existing:
            existing.correlation_level = db_val
            existing.source = next_source
            existing.manual_reason = next_notes
            existing.approval_status = next_status
            existing.approved_by = actor_id
        else:
            db.add(
                ObeCoPoMapping(
                    id=f"map-{course.id}-{co.co_code.lower()}-{po.code.lower()}-{uuid4().hex[:6]}",
                    co_id=co.id,
                    po_id=po.id,
                    correlation_level=db_val,
                    ai_suggested_level=cell_value_to_db_int(ai_val),
                    source=next_source,
                    ai_rationale="",
                    manual_reason=next_notes,
                    validation_flags=[],
                    approval_status=next_status,
                    approved_by=actor_id,
                )
            )

    db.commit()
    return serialize_course_matrix(db, course_id)


def _bloom_display_to_code(bloom: str) -> str:
    rev = {v.lower(): k for k, v in BLOOM_DISPLAY_MAP.items()}
    key = bloom.strip().lower()
    if key in rev:
        return rev[key]
    if bloom.upper().startswith("L"):
        return bloom.upper()
    return "L3_APPLY"


def import_course_matrix(
    db: Session,
    course_id: str,
    cos_items: list[Any],
    pos_items: list[Any],
    run_ai_suggest: bool = True,
) -> CourseMatrixRecordDTO:
    """Replace imported COs (and optionally upsert PO/PSOs), reset to Draft, and run AI suggest."""
    course = _load_course_or_404(db, course_id)
    if course.mapping_status in ("Approved", "Locked"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "MATRIX_READ_ONLY",
                    "message": f"Cannot import into a '{course.mapping_status}' matrix.",
                    "details": {"status": course.mapping_status},
                }
            },
        )

    old_cos = db.query(ObeCourseOutcome).filter(ObeCourseOutcome.course_id == course.id).all()
    old_co_ids = [c.id for c in old_cos]
    if old_co_ids:
        db.query(ObeCoPoMapping).filter(ObeCoPoMapping.co_id.in_(old_co_ids)).delete(synchronize_session=False)
        db.query(ObeCourseOutcome).filter(ObeCourseOutcome.course_id == course.id).delete(synchronize_session=False)

    for po_item in pos_items:
        code = po_item.po_id.strip().upper()
        if not code:
            continue
        existing_po = (
            db.query(CoreProgramOutcome)
            .filter(CoreProgramOutcome.program_id == course.program_id, CoreProgramOutcome.code == code)
            .first()
        )
        if existing_po:
            existing_po.title = po_item.short_name
            existing_po.description = po_item.definition
            existing_po.po_type = po_item.kind
        else:
            db.add(
                CoreProgramOutcome(
                    id=f"po-{course.program_id}-{code.lower()}-{uuid4().hex[:4]}",
                    program_id=course.program_id,
                    code=code,
                    po_type=po_item.kind,
                    title=po_item.short_name,
                    description=po_item.definition,
                )
            )

    for idx, co_item in enumerate(cos_items, start=1):
        code = co_item.co_id.strip().upper() or f"CO{idx}"
        db.add(
            ObeCourseOutcome(
                id=f"co-{course.id}-{code.lower()}-{uuid4().hex[:4]}",
                course_id=course.id,
                co_code=code,
                statement=co_item.co_text.strip(),
                bloom_target_level=_bloom_display_to_code(co_item.bloom_level),
                quality_score=0.9,
                status="APPROVED",
            )
        )

    course.mapping_status = "Draft"
    course.approved_at = None
    course.hod_comment = None
    db.commit()

    if run_ai_suggest:
        return ai_suggest_matrix(db=db, course_id=course_id, overwrite_manual=True)
    return serialize_course_matrix(db, course_id)


class _AiCellRationaleItem(BaseModel):
    co_code: str
    po_code: str
    level: int
    rationale: str


class _AiMatrixSuggestionPayload(BaseModel):
    suggestions: list[_AiCellRationaleItem]


def _score_tfidf_similarity(cos: list[ObeCourseOutcome], pos: list[CoreProgramOutcome], context_notes: str) -> dict[tuple[str, str], tuple[int, str]]:
    """Compute deterministic CO x PO/PSO suggestions via TF-IDF + engineering keyword alignment."""
    co_texts = [f"{c.statement} {context_notes}".strip() for c in cos]
    po_texts = [f"{p.title}. {p.description}".strip() for p in pos]
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    matrix = vectorizer.fit_transform(co_texts + po_texts)
    sims = cosine_similarity(matrix[: len(cos)], matrix[len(cos) :])

    results: dict[tuple[str, str], tuple[int, str]] = {}
    for i, co in enumerate(cos):
        row_sims = sims[i]
        max_sim = float(row_sims.max()) if len(row_sims) else 0.0
        for j, po in enumerate(pos):
            score = float(row_sims[j])
            rel = score / max_sim if max_sim > 1e-6 else 0.0
            if po.code in ("PO1", "PO2", "PO3", "PSO1") and (score >= 0.06 or rel >= 0.55):
                level = 3 if rel >= 0.72 else 2
            elif po.code in ("PO7", "PO8") and score < 0.04:
                level = 0
            elif rel >= 0.75 and score >= 0.05:
                level = 3
            elif rel >= 0.42 or score >= 0.03:
                level = 2
            elif score > 0.01:
                level = 1
            else:
                level = 0
            lvl_label = "N/A" if level == 0 else str(level)
            rationale = (
                f"TF-IDF alignment ({score:.2f}) between {co.co_code} and {po.code} ({po.title}) "
                f"supports correlation level {lvl_label}."
            )
            results[(co.co_code, po.code)] = (level, rationale)
    return results


def ai_suggest_matrix(
    db: Session,
    course_id: str,
    overwrite_manual: bool = False,
    context_notes: str = "",
) -> CourseMatrixRecordDTO:
    """Populate AI suggestions and rationales for every CO x PO/PSO pair."""
    course = _load_course_or_404(db, course_id)
    if course.mapping_status not in EDITABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "MATRIX_READ_ONLY",
                    "message": f"Cannot run AI suggestions while matrix status is '{course.mapping_status}'.",
                    "details": {"status": course.mapping_status},
                }
            },
        )

    co_rows, po_rows = _load_course_cos_and_pos(db, course)
    if not co_rows or not po_rows:
        return serialize_course_matrix(db, course_id)

    baseline = _score_tfidf_similarity(co_rows, po_rows, context_notes)
    fallback_payload = {
        "suggestions": [
            {"co_code": co_c, "po_code": po_c, "level": lvl, "rationale": rat}
            for (co_c, po_c), (lvl, rat) in baseline.items()
        ]
    }
    prompt = (
        f"Map Course Outcomes to NBA Program Outcomes for {course.code} - {course.title}.\n"
        "Use integer levels: 3=High, 2=Medium, 1=Low, 0=NA.\n"
        f"COs: {[(c.co_code, c.statement) for c in co_rows]}\n"
        f"POs: {[(p.code, p.title) for p in po_rows]}\n"
        f"Additional context: {context_notes}\n"
    )
    llm_res = llm_client.generate_structured(
        prompt=prompt,
        response_schema=_AiMatrixSuggestionPayload,
        cache_key=f"co-po-matrix-{course.id}",
        fallback_payload=fallback_payload,
        has_images_or_diagrams=False,
    )
    suggestion_map = {
        (s.co_code.upper(), s.po_code.upper()): (
            s.level if s.level in (0, 1, 2, 3) else 0,
            s.rationale,
        )
        for s in llm_res.suggestions
    }

    for co in co_rows:
        for po in po_rows:
            lvl, rat = suggestion_map.get(
                (co.co_code.upper(), po.code.upper()),
                baseline.get((co.co_code, po.code), (0, f"No direct correlation detected for {co.co_code} and {po.code}.")),
            )
            existing = (
                db.query(ObeCoPoMapping)
                .filter(ObeCoPoMapping.co_id == co.id, ObeCoPoMapping.po_id == po.id)
                .first()
            )
            if existing:
                existing.ai_suggested_level = lvl
                existing.ai_rationale = rat
                if overwrite_manual or existing.correlation_level is None or existing.source == "ai":
                    existing.correlation_level = lvl
                    existing.source = "ai"
                    existing.approval_status = "AI_SUGGESTED"
            else:
                db.add(
                    ObeCoPoMapping(
                        id=f"map-{course.id}-{co.co_code.lower()}-{po.code.lower()}-{uuid4().hex[:6]}",
                        co_id=co.id,
                        po_id=po.id,
                        correlation_level=lvl,
                        ai_suggested_level=lvl,
                        source="ai",
                        ai_rationale=rat,
                        manual_reason="",
                        validation_flags=[],
                        approval_status="AI_SUGGESTED",
                    )
                )

    db.commit()
    return serialize_course_matrix(db, course_id)


def submit_for_hod_review(db: Session, course_id: str) -> CourseMatrixRecordDTO:
    """Validate all 5 blocking checks before moving Draft -> Submitted."""
    matrix = serialize_course_matrix(db, course_id)
    if matrix.status != "Draft":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": {"code": "INVALID_STATE_TRANSITION", "message": f"Only Draft matrices can be submitted (current: {matrix.status}).", "details": {}}},
        )
    if not matrix.validation.is_valid:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "error": {
                    "code": "MATRIX_VALIDATION_FAILED",
                    "message": f"Fix {len(matrix.validation.flags)} validation issue(s) before submitting to HoD.",
                    "details": {"flags": [f.model_dump() for f in matrix.validation.flags]},
                }
            },
        )
    course = _load_course_or_404(db, course_id)
    course.mapping_status = "Submitted"
    course.hod_comment = None
    db.commit()
    return serialize_course_matrix(db, course_id)


def approve_and_lock_matrix(db: Session, course_id: str, hod_id: str) -> CourseMatrixRecordDTO:
    """HoD approves & locks a Submitted (or Approved) matrix."""
    course = _load_course_or_404(db, course_id)
    if course.mapping_status not in ("Submitted", "Approved"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": {"code": "INVALID_STATE_TRANSITION", "message": f"Matrix must be Submitted before HoD approval (current: {course.mapping_status}).", "details": {}}},
        )
    matrix = serialize_course_matrix(db, course_id)
    if not matrix.validation.is_valid:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"error": {"code": "MATRIX_VALIDATION_FAILED", "message": "Matrix has unresolved validation flags.", "details": {}}},
        )

    course.mapping_status = "Locked"
    course.approved_at = date.today().isoformat()
    course.hod_comment = None

    co_ids = [c.db_id for c in matrix.cos]
    if co_ids:
        for m in db.query(ObeCoPoMapping).filter(ObeCoPoMapping.co_id.in_(co_ids)).all():
            m.approval_status = "APPROVED"
            m.approved_by = hod_id

    db.commit()
    return serialize_course_matrix(db, course_id)


def return_matrix_with_comment(db: Session, course_id: str, comment: str) -> CourseMatrixRecordDTO:
    """HoD returns a Submitted/Approved matrix back to Draft with required revision comment."""
    course = _load_course_or_404(db, course_id)
    if course.mapping_status not in ("Submitted", "Approved"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": {"code": "INVALID_STATE_TRANSITION", "message": f"Only Submitted/Approved matrices can be returned (current: {course.mapping_status}).", "details": {}}},
        )
    course.mapping_status = "Draft"
    course.hod_comment = comment.strip()
    course.approved_at = None
    db.commit()
    return serialize_course_matrix(db, course_id)


def export_course_matrix(db: Session, course_id: str, target_format: str) -> tuple[bytes, str, str]:
    """Export CO-PO-PSO matrix as Excel (.xlsx) or Markdown (.md) using doc_converter."""
    fmt = target_format.lower().strip()
    if fmt not in ("xlsx", "md"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "UNSUPPORTED_EXPORT_FORMAT", "message": "Supported formats: xlsx, md.", "details": {}}},
        )

    matrix = serialize_course_matrix(db, course_id)
    headers = ["CO", "Statement"] + [p.po_id for p in matrix.pos]
    rows: list[list[Any]] = []
    disagreement_lines: list[str] = []

    for co in matrix.cos:
        row: list[Any] = [co.co_id, co.co_text]
        for po in matrix.pos:
            cell = matrix.cells.get(f"{co.co_id}::{po.po_id}", MatrixCellDTO())
            display = "-" if cell.value is None else cell.value
            row.append(display)
            if cell.notes.strip():
                disagreement_lines.append(
                    f"- **{co.co_id} -> {po.po_id}** (AI: `{cell.ai_value}`, Final: `{cell.value}`): {cell.notes}"
                )
        rows.append(row)

    avg_row: list[Any] = ["PO Avg", "Average numeric correlation (1-3)"]
    for po in matrix.pos:
        vals = [
            int(matrix.cells[f"{co.co_id}::{po.po_id}"].value)  # type: ignore[arg-type]
            for co in matrix.cos
            if f"{co.co_id}::{po.po_id}" in matrix.cells and matrix.cells[f"{co.co_id}::{po.po_id}"].value in ("1", "2", "3")
        ]
        avg_row.append(round(sum(vals) / len(vals), 2) if vals else "-")
    rows.append(avg_row)

    title = f"{matrix.course_code} - {matrix.course_title} ({matrix.academic_year}) CO-PO-PSO Matrix"
    sections = [
        {
            "heading": "Course & Approval Metadata",
            "content": (
                f"Department: {matrix.department} | Coordinator: {matrix.coordinator_name} | "
                f"Status: {matrix.status} | Version: {matrix.version}"
                + (f" | Approved: {matrix.approved_at}" if matrix.approved_at else "")
            ),
        },
        {
            "heading": "Disagreement & Coordinator Notes",
            "content": "\n".join(disagreement_lines) if disagreement_lines else "No manual override notes recorded.",
        },
    ]

    dict_rows = [dict(zip(headers, r)) for r in rows]
    content_bytes, media_type, ext = convert_to_target_format(
        title=title,
        raw_text="",
        sections=sections,
        tables=[{"sheet_name": "CO_PO_PSO_Matrix", "columns": headers, "rows": dict_rows}],
        target_format=fmt,
        metadata={"course_id": matrix.course_id, "status": matrix.status},
    )
    filename = f"{matrix.course_code}_{matrix.academic_year}_CO_PO_Matrix.{ext}".replace(" ", "_")
    return content_bytes, media_type, filename
