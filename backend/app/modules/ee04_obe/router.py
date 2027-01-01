"""FastAPI router for EE04 OBE scaffolding, sorted document uploads, and conversion."""

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, require_role
from app.modules.ee04_obe.co_po_mapping_service import (
    ai_suggest_matrix,
    approve_and_lock_matrix,
    export_course_matrix,
    import_course_matrix,
    list_course_matrices,
    return_matrix_with_comment,
    serialize_course_matrix,
    submit_for_hod_review,
    update_matrix_cells,
)
from app.modules.ee04_obe.co_setting_engine import (
    analyze_co_statement,
    check_bloom_progression,
    generate_co_setting_session,
    refine_co_setting_session,
    terminate_and_commit_session,
)
from app.modules.ee04_obe.models import (
    ObeCoDraftSession,
    ObeCoPoMapping,
    ObeCourseOutcome,
    ObeCqiActionPlan,
    ObeDocument,
    ObeLessonPlan,
    ObeQuestionCoMapping,
)
from app.modules.ee04_obe.schemas import (
    CoDiagnoseRequest,
    CoPoMappingCellDTO,
    CoPoMatrixUpsertRequest,
    CoSettingGenerateRequest,
    CoSettingRefineRequest,
    CoSettingSessionResponse,
    CoSettingTerminateRequest,
    CoSingleUpdateRequest,
    CoSystemOneAnalyzeResponse,
    CourseMatrixRecordDTO,
    CourseOutcomeDTO,
    CourseOutcomesUpsertRequest,
    DocumentDetailResponse,
    DocumentSummaryDTO,
    DocumentUploadResponse,
    MatrixAiSuggestRequest,
    MatrixCellsUpdateRequest,
    MatrixImportRequest,
    MatrixReturnRequest,
    RawConvertRequest,
)
from app.modules.ee04_obe.system_one_analyzer import analyze_course_outcomes_system_one
from app.shared.contracts import UserRole
from app.shared.doc_converter import (
    SUPPORTED_OUTPUT_FORMATS,
    classify_and_route_document,
    convert_to_target_format,
    parse_document_bytes,
)

router = APIRouter(prefix="/obe", tags=["EE04 OBE & Document Pipeline"])

UPLOAD_ROOT = Path(__file__).resolve().parents[3] / "uploads"


@router.post("/courses/{course_id}/documents/upload", response_model=DocumentUploadResponse)
async def upload_and_route_document(
    course_id: str,
    file: UploadFile = File(...),
    doc_type: str = Form("AUTO"),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role([UserRole.FACULTY, UserRole.ADMIN, UserRole.HOD, UserRole.IQAC])),
) -> DocumentUploadResponse:
    """Upload any academic document, parse it, and route it directly to its target module."""
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "EMPTY_FILE", "message": "Uploaded file is empty.", "details": {}}},
        )

    filename = file.filename or "uploaded_document.txt"
    parsed = parse_document_bytes(filename, raw_bytes)
    routing = classify_and_route_document(filename, parsed, requested_doc_type=doc_type)

    dest_dir = UPLOAD_ROOT / course_id / routing.target_destination
    dest_dir.mkdir(parents=True, exist_ok=True)
    doc_id = str(uuid4())
    safe_name = f"{doc_id[:8]}_{Path(filename).name}"
    stored_file = dest_dir / safe_name
    stored_file.write_bytes(raw_bytes)

    extracted_payload = {
        "raw_text": parsed.raw_text,
        "sections": parsed.sections,
        "tables": parsed.tables,
        "page_count": parsed.page_count,
        "has_images_or_diagrams": parsed.has_images_or_diagrams,
        "diagram_pages": parsed.diagram_pages,
        "diagram_previews_b64": parsed.diagram_previews_b64,
        "recommended_llm": parsed.recommended_llm,
    }

    record = ObeDocument(
        id=doc_id,
        course_id=course_id,
        original_filename=filename,
        source_extension=parsed.detected_extension,
        doc_type=routing.doc_type,
        target_destination=routing.target_destination,
        routing_confidence=routing.confidence,
        routing_reason=routing.reason,
        storage_path=str(stored_file),
        parse_status="PARSED",
        extracted_payload=extracted_payload,
        uploaded_by=user.id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return DocumentUploadResponse(
        id=record.id,
        course_id=record.course_id,
        original_filename=record.original_filename,
        source_extension=record.source_extension,
        doc_type=record.doc_type,
        target_destination=record.target_destination,
        routing_confidence=record.routing_confidence,
        routing_reason=record.routing_reason,
        storage_path=record.storage_path,
        page_count=parsed.page_count,
        sections_count=len(parsed.sections),
        tables_count=len(parsed.tables),
        text_preview=parsed.raw_text[:400],
        available_export_formats=sorted(SUPPORTED_OUTPUT_FORMATS),
        has_images_or_diagrams=parsed.has_images_or_diagrams,
        diagram_pages=parsed.diagram_pages,
        recommended_llm=parsed.recommended_llm,
        created_at=record.created_at,
    )


@router.post("/courses/{course_id}/documents/upload-batch", response_model=list[DocumentUploadResponse])
async def upload_and_route_batch(
    course_id: str,
    files: list[UploadFile] = File(...),
    doc_type: str = Form("AUTO"),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role([UserRole.FACULTY, UserRole.ADMIN, UserRole.HOD, UserRole.IQAC])),
) -> list[DocumentUploadResponse]:
    """Upload multiple documents at once and sort each directly to its target destination."""
    results: list[DocumentUploadResponse] = []
    for f in files:
        res = await upload_and_route_document(course_id=course_id, file=f, doc_type=doc_type, db=db, user=user)
        results.append(res)
    return results


@router.get("/courses/{course_id}/documents", response_model=list[DocumentSummaryDTO])
def list_routed_documents(
    course_id: str,
    target_destination: str | None = Query(default=None),
    doc_type: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
) -> list[DocumentSummaryDTO]:
    """List course documents filtered by routed destination (e.g., 1.1_CO_SETTING)."""
    query = db.query(ObeDocument).filter(ObeDocument.course_id == course_id)
    if target_destination:
        query = query.filter(ObeDocument.target_destination == target_destination)
    if doc_type:
        query = query.filter(ObeDocument.doc_type == doc_type.upper())

    rows = query.order_by(ObeDocument.created_at.desc()).all()
    return [
        DocumentSummaryDTO(
            id=r.id,
            course_id=r.course_id,
            original_filename=r.original_filename,
            source_extension=r.source_extension,
            doc_type=r.doc_type,
            target_destination=r.target_destination,
            routing_confidence=r.routing_confidence,
            parse_status=r.parse_status,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/documents/{doc_id}", response_model=DocumentDetailResponse)
def get_document_detail(
    doc_id: str,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
) -> DocumentDetailResponse:
    """Return full extracted text, sections, tables, and routing metadata for a document."""
    r = db.query(ObeDocument).filter(ObeDocument.id == doc_id).first()
    if not r:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "DOC_NOT_FOUND", "message": "Document not found.", "details": {}}},
        )
    return DocumentDetailResponse(
        id=r.id,
        course_id=r.course_id,
        original_filename=r.original_filename,
        source_extension=r.source_extension,
        doc_type=r.doc_type,
        target_destination=r.target_destination,
        routing_confidence=r.routing_confidence,
        routing_reason=r.routing_reason,
        storage_path=r.storage_path,
        parse_status=r.parse_status,
        extracted_payload=r.extracted_payload,
        created_at=r.created_at,
    )


@router.post("/documents/{doc_id}/convert")
def convert_uploaded_document(
    doc_id: str,
    target_format: str = Query(..., description="txt, md, json, csv, xlsx, or pdf"),
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
) -> Response:
    """Convert any stored document into txt, md, json, csv, xlsx, or pdf."""
    r = db.query(ObeDocument).filter(ObeDocument.id == doc_id).first()
    if not r:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "DOC_NOT_FOUND", "message": "Document not found.", "details": {}}},
        )

    payload = r.extracted_payload or {}
    try:
        out_bytes, media_type, download_name = convert_to_target_format(
            title=Path(r.original_filename).stem,
            raw_text=payload.get("raw_text", ""),
            tables=payload.get("tables", []),
            sections=payload.get("sections", []),
            target_format=target_format,
            metadata={"course_id": r.course_id, "doc_type": r.doc_type, "routed_to": r.target_destination},
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "UNSUPPORTED_FORMAT", "message": str(exc), "details": {}}},
        )

    return Response(
        content=out_bytes,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{download_name}"'},
    )


@router.post("/documents/convert-raw")
def convert_raw_payload(
    payload: RawConvertRequest,
    _: CurrentUser = Depends(get_current_user),
) -> Response:
    """Convert structured CO/PO JSON or text directly into md, xlsx, pdf, csv, json, or txt."""
    raw_text = payload.raw_text
    if not raw_text and payload.sections:
        raw_text = "\n\n".join(f"{s.get('heading', '')}\n{s.get('content', '')}" for s in payload.sections)

    out_bytes, media_type, download_name = convert_to_target_format(
        title=payload.title,
        raw_text=raw_text,
        tables=payload.tables,
        sections=payload.sections,
        target_format=payload.target_format,
        metadata=payload.metadata,
    )
    return Response(
        content=out_bytes,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{download_name}"'},
    )


@router.get("/courses/{course_id}/cos", response_model=list[CourseOutcomeDTO])
def list_course_outcomes(
    course_id: str,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
) -> list[CourseOutcomeDTO]:
    """Retrieve all Course Outcomes (approved or drafted) for a course."""
    rows = db.query(ObeCourseOutcome).filter(ObeCourseOutcome.course_id == course_id).order_by(ObeCourseOutcome.co_code).all()
    return [
        CourseOutcomeDTO(
            id=r.id,
            co_code=r.co_code,
            statement=r.statement,
            bloom_target_level=r.bloom_target_level,
            quality_score=r.quality_score,
            quality_feedback=r.quality_feedback,
            older_attainment_pct=r.older_attainment_pct,
            status=r.status,  # type: ignore[arg-type]
        )
        for r in rows
    ]


@router.put("/courses/{course_id}/cos", response_model=list[CourseOutcomeDTO])
def save_course_outcomes(
    course_id: str,
    payload: CourseOutcomesUpsertRequest,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_role([UserRole.FACULTY, UserRole.ADMIN, UserRole.HOD])),
) -> list[CourseOutcomeDTO]:
    """Persist COs (supports 1.1 early-termination save directly into available CO list)."""
    saved: list[ObeCourseOutcome] = []
    for item in payload.outcomes:
        co_code = item.co_code.upper()
        existing = (
            db.query(ObeCourseOutcome)
            .filter(ObeCourseOutcome.course_id == course_id, ObeCourseOutcome.co_code == co_code)
            .first()
        )
        if not existing and item.id:
            existing = db.query(ObeCourseOutcome).filter(ObeCourseOutcome.id == item.id).first()
        co_id = existing.id if existing else (item.id or f"co-{course_id.removeprefix('course-')}-{co_code.lower()}")
        if existing:
            existing.co_code = item.co_code
            existing.statement = item.statement
            existing.bloom_target_level = item.bloom_target_level
            existing.quality_score = item.quality_score
            existing.quality_feedback = item.quality_feedback
            existing.older_attainment_pct = item.older_attainment_pct
            existing.status = item.status
            saved.append(existing)
        else:
            row = ObeCourseOutcome(
                id=co_id,
                course_id=course_id,
                co_code=item.co_code,
                statement=item.statement,
                bloom_target_level=item.bloom_target_level,
                quality_score=item.quality_score,
                quality_feedback=item.quality_feedback,
                older_attainment_pct=item.older_attainment_pct,
                status=item.status,
            )
            db.add(row)
            saved.append(row)
    db.commit()
    return [
        CourseOutcomeDTO(
            id=r.id,
            co_code=r.co_code,
            statement=r.statement,
            bloom_target_level=r.bloom_target_level,
            quality_score=r.quality_score,
            quality_feedback=r.quality_feedback,
            older_attainment_pct=r.older_attainment_pct,
            status=r.status,  # type: ignore[arg-type]
        )
        for r in saved
    ]


@router.get("/courses/{course_id}/mappings", response_model=list[CoPoMappingCellDTO])
def list_co_po_mappings(
    course_id: str,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
) -> list[CoPoMappingCellDTO]:
    """List saved CO-PO-PSO correlation cells (1/2/3/None) for a course."""
    co_ids = [c.id for c in db.query(ObeCourseOutcome).filter(ObeCourseOutcome.course_id == course_id).all()]
    if not co_ids:
        return []
    rows = db.query(ObeCoPoMapping).filter(ObeCoPoMapping.co_id.in_(co_ids)).all()
    return [
        CoPoMappingCellDTO(
            co_id=r.co_id,
            po_id=r.po_id,
            correlation_level=r.correlation_level,  # type: ignore[arg-type]
            ai_suggested_level=r.ai_suggested_level,  # type: ignore[arg-type]
            ai_rationale=r.ai_rationale,
            manual_reason=r.manual_reason,
            approval_status=r.approval_status,  # type: ignore[arg-type]
        )
        for r in rows
    ]


@router.put("/courses/{course_id}/mappings", response_model=list[CoPoMappingCellDTO])
def save_co_po_mappings(
    course_id: str,
    payload: CoPoMatrixUpsertRequest,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role([UserRole.FACULTY, UserRole.ADMIN, UserRole.HOD])),
) -> list[CoPoMappingCellDTO]:
    """Persist CO-PO-PSO matrix values (1, 2, 3, or null for N/A)."""
    results: list[ObeCoPoMapping] = []
    for cell in payload.mappings:
        existing = (
            db.query(ObeCoPoMapping)
            .filter(ObeCoPoMapping.co_id == cell.co_id, ObeCoPoMapping.po_id == cell.po_id)
            .first()
        )
        if existing:
            existing.correlation_level = cell.correlation_level
            existing.ai_suggested_level = cell.ai_suggested_level
            existing.ai_rationale = cell.ai_rationale
            existing.manual_reason = cell.manual_reason
            existing.approval_status = cell.approval_status
            existing.approved_by = user.id
            results.append(existing)
        else:
            row = ObeCoPoMapping(
                id=str(uuid4()),
                co_id=cell.co_id,
                po_id=cell.po_id,
                correlation_level=cell.correlation_level,
                ai_suggested_level=cell.ai_suggested_level,
                ai_rationale=cell.ai_rationale,
                manual_reason=cell.manual_reason,
                approval_status=cell.approval_status,
                approved_by=user.id,
            )
            db.add(row)
            results.append(row)
    db.commit()
    return [
        CoPoMappingCellDTO(
            co_id=r.co_id,
            po_id=r.po_id,
            correlation_level=r.correlation_level,  # type: ignore[arg-type]
            ai_suggested_level=r.ai_suggested_level,  # type: ignore[arg-type]
            ai_rationale=r.ai_rationale,
            manual_reason=r.manual_reason,
            approval_status=r.approval_status,  # type: ignore[arg-type]
        )
        for r in results
    ]


@router.post("/courses/{course_id}/co-setting/diagnose")
def diagnose_co_drafts(
    course_id: str,
    payload: CoDiagnoseRequest,
    _: CurrentUser = Depends(get_current_user),
) -> dict:
    """First-view diagnostics: Bloom verb highlights, vague words, packed COs & climb check."""
    analyzed = [analyze_co_statement(o.co_code, o.statement) for o in payload.outcomes]
    return {
        "course_id": course_id,
        "bloom_progression": check_bloom_progression(analyzed),
        "outcomes": analyzed,
    }


@router.post("/courses/{course_id}/co-setting/analyze", response_model=CoSystemOneAnalyzeResponse)
async def analyze_co_drafts_system_one(
    course_id: str,
    payload: CoDiagnoseRequest,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
) -> CoSystemOneAnalyzeResponse:
    """Analyze selected COs using NVIDIA System One (ported from root analyze.py) and persist for saved COs."""
    result = await analyze_course_outcomes_system_one(
        course_id=course_id,
        outcomes=[(o.co_code, o.statement) for o in payload.outcomes],
    )
    analyzed_at = datetime.now(timezone.utc).isoformat()
    existing_rows = (
        db.query(ObeCourseOutcome)
        .filter(ObeCourseOutcome.course_id == course_id)
        .all()
    )
    by_code = {r.co_code.upper(): r for r in existing_rows}
    updated = False
    for item in result.get("outcomes", []):
        row = by_code.get(item["co_code"].upper())
        if not row:
            continue
        feedback = dict(row.quality_feedback or {})
        feedback["system_one"] = {
            "score": item["score"],
            "criteria": item["criteria"],
            "flagged_criteria": item["flagged_criteria"],
            "flagged_regions": item["flagged_regions"],
            "annotated_statement": item["annotated_statement"],
            "model": result["model"],
            "analyzed_at": analyzed_at,
            "statement": item["statement"],
        }
        row.quality_feedback = feedback
        row.quality_score = round(item["score"] / 100.0, 4)
        updated = True
    if updated:
        db.commit()
    return CoSystemOneAnalyzeResponse.model_validate(result)


@router.post("/courses/{course_id}/co-setting/generate", response_model=CoSettingSessionResponse)
def generate_co_options(
    course_id: str,
    payload: CoSettingGenerateRequest,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_role([UserRole.FACULTY, UserRole.ADMIN, UserRole.HOD])),
) -> CoSettingSessionResponse:
    """1.1 CO Setting: validate >=1 optional input, generate multi-option drafts & preview impact."""
    result = generate_co_setting_session(
        db=db,
        course_id=course_id,
        syllabus_text=payload.syllabus_text,
        syllabus_doc_id=payload.syllabus_doc_id,
        older_co_attainment=payload.older_co_attainment,
        guiding_prompt=payload.guiding_prompt,
        current_co_draft=[c.model_dump() for c in payload.current_co_draft],
        doc_ids=payload.doc_ids,
        context_notes=payload.context_notes,
    )
    return CoSettingSessionResponse.model_validate(result)


@router.get("/co-setting/sessions/{session_id}", response_model=CoSettingSessionResponse)
def get_co_setting_session(
    session_id: str,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
) -> CoSettingSessionResponse:
    """Fetch a saved 1.1 CO draft session and its current iteration options."""
    s = db.query(ObeCoDraftSession).filter(ObeCoDraftSession.id == session_id).first()
    if not s:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "SESSION_NOT_FOUND", "message": "CO draft session not found.", "details": {}}},
        )
    return CoSettingSessionResponse(
        session_id=s.id,
        course_id=s.course_id,
        iteration=s.iteration,
        status=s.status,
        first_view_diagnostics=[],
        draft_options=s.draft_options_json or [],
    )


@router.post("/co-setting/sessions/{session_id}/refine", response_model=CoSettingSessionResponse)
def refine_co_options(
    session_id: str,
    payload: CoSettingRefineRequest,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_role([UserRole.FACULTY, UserRole.ADMIN, UserRole.HOD])),
) -> CoSettingSessionResponse:
    """Recursively refine unlocked COs using NL prompt + optional Bloom target."""
    result = refine_co_setting_session(
        db=db,
        session_id=session_id,
        selected_option_id=payload.selected_option_id,
        nl_prompt=payload.nl_prompt,
        bloom_target=payload.bloom_target,
        target_co_codes=payload.target_co_codes,
        locked_co_codes=payload.locked_co_codes,
    )
    return CoSettingSessionResponse.model_validate(result)


@router.post("/co-setting/sessions/{session_id}/terminate", response_model=list[CourseOutcomeDTO])
def terminate_co_session(
    session_id: str,
    payload: CoSettingTerminateRequest,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_role([UserRole.FACULTY, UserRole.ADMIN, UserRole.HOD])),
) -> list[CourseOutcomeDTO]:
    """Terminate 1.1 at any step and commit selected COs into the available CO list for 1.2."""
    rows = terminate_and_commit_session(
        db=db,
        session_id=session_id,
        selected_option_id=payload.selected_option_id,
        final_status=payload.final_status,
    )
    return [
        CourseOutcomeDTO(
            id=r.id,
            co_code=r.co_code,
            statement=r.statement,
            bloom_target_level=r.bloom_target_level,
            quality_score=r.quality_score,
            quality_feedback=r.quality_feedback,
            older_attainment_pct=r.older_attainment_pct,
            status=r.status,  # type: ignore[arg-type]
        )
        for r in rows
    ]


@router.patch("/courses/{course_id}/cos/{co_id}", response_model=CourseOutcomeDTO)
def update_single_course_outcome(
    course_id: str,
    co_id: str,
    payload: CoSingleUpdateRequest,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_role([UserRole.FACULTY, UserRole.ADMIN, UserRole.HOD])),
) -> CourseOutcomeDTO:
    """Update a single CO statement (BagView inline edit or FactoryView replace)."""
    row = (
        db.query(ObeCourseOutcome)
        .filter(
            ObeCourseOutcome.course_id == course_id,
            (ObeCourseOutcome.id == co_id) | (ObeCourseOutcome.co_code == co_id.upper()),
        )
        .first()
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "CO_NOT_FOUND", "message": f"CO '{co_id}' not found in '{course_id}'.", "details": {}}},
        )

    new_statement = payload.statement.strip()
    statement_changed = new_statement != row.statement.strip()
    diag = analyze_co_statement(row.co_code, new_statement)
    row.statement = new_statement
    if payload.bloom_target_level:
        row.bloom_target_level = payload.bloom_target_level
    elif diag.get("bloom_level"):
        row.bloom_target_level = diag["bloom_level"]
    existing_feedback = dict(row.quality_feedback or {})
    if statement_changed:
        # Clear stale System One analysis when the CO wording changes.
        row.quality_score = diag.get("quality_score", row.quality_score)
        row.quality_feedback = diag
    else:
        row.quality_feedback = existing_feedback
    db.commit()
    db.refresh(row)
    return CourseOutcomeDTO(
        id=row.id,
        co_code=row.co_code,
        statement=row.statement,
        bloom_target_level=row.bloom_target_level,
        quality_score=row.quality_score,
        quality_feedback=row.quality_feedback,
        older_attainment_pct=row.older_attainment_pct,
        status=row.status,  # type: ignore[arg-type]
    )


@router.delete("/courses/{course_id}/cos/{co_id}")
def delete_single_course_outcome(
    course_id: str,
    co_id: str,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_role([UserRole.FACULTY, UserRole.ADMIN, UserRole.HOD])),
) -> dict:
    """Delete a saved Course Outcome and any dependent CO mappings."""
    row = (
        db.query(ObeCourseOutcome)
        .filter(
            ObeCourseOutcome.course_id == course_id,
            (ObeCourseOutcome.id == co_id) | (ObeCourseOutcome.co_code == co_id.upper()),
        )
        .first()
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "CO_NOT_FOUND", "message": f"CO '{co_id}' not found in '{course_id}'.", "details": {}}},
        )

    db.query(ObeCoPoMapping).filter(ObeCoPoMapping.co_id == row.id).delete(synchronize_session=False)
    db.query(ObeLessonPlan).filter(ObeLessonPlan.co_id == row.id).delete(synchronize_session=False)
    db.query(ObeQuestionCoMapping).filter(ObeQuestionCoMapping.co_id == row.id).delete(synchronize_session=False)
    db.query(ObeCqiActionPlan).filter(ObeCqiActionPlan.co_id == row.id).delete(synchronize_session=False)
    deleted_id = row.id
    deleted_code = row.co_code
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": deleted_id, "co_code": deleted_code}


@router.get("/co-po-mapping/courses", response_model=list[CourseMatrixRecordDTO])
def list_mapping_courses(
    academic_year: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
) -> list[CourseMatrixRecordDTO]:
    """List CO-PO/PSO matrices matching guru-ui CourseMatrixRecord schema."""
    return list_course_matrices(db=db, academic_year=academic_year)


@router.get("/co-po-mapping/courses/{course_id}", response_model=CourseMatrixRecordDTO)
def get_mapping_course(
    course_id: str,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
) -> CourseMatrixRecordDTO:
    """Get a single course's CO-PO/PSO matrix with server-computed validation flags."""
    return serialize_course_matrix(db=db, course_id=course_id)


@router.put("/co-po-mapping/courses/{course_id}/cells", response_model=CourseMatrixRecordDTO)
def put_mapping_cells(
    course_id: str,
    payload: MatrixCellsUpdateRequest,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role([UserRole.FACULTY, UserRole.ADMIN, UserRole.HOD])),
) -> CourseMatrixRecordDTO:
    """Save cell edits, notes-only blur updates, or AI acceptances."""
    return update_matrix_cells(
        db=db,
        course_id=course_id,
        updates=payload.cells,
        actor_id=user.id,
        strict_disagreement_notes=payload.strict_disagreement_notes,
    )


@router.post("/co-po-mapping/courses/{course_id}/import", response_model=CourseMatrixRecordDTO)
def post_import_matrix(
    course_id: str,
    payload: MatrixImportRequest,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_role([UserRole.FACULTY, UserRole.ADMIN, UserRole.HOD])),
) -> CourseMatrixRecordDTO:
    """Import parsed COs/POs from Excel/CSV template and run AI correlation suggestions."""
    return import_course_matrix(
        db=db,
        course_id=course_id,
        cos_items=payload.cos,
        pos_items=payload.pos,
        run_ai_suggest=payload.run_ai_suggest,
    )


@router.post("/co-po-mapping/courses/{course_id}/ai-suggest", response_model=CourseMatrixRecordDTO)
def post_ai_suggest_matrix(
    course_id: str,
    payload: MatrixAiSuggestRequest,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_role([UserRole.FACULTY, UserRole.ADMIN, UserRole.HOD])),
) -> CourseMatrixRecordDTO:
    """Compute Nemotron Decision AI correlation suggestions & rationales across all CO x PO/PSO cells."""
    return ai_suggest_matrix(
        db=db,
        course_id=course_id,
        overwrite_manual=payload.overwrite_manual,
        context_notes=payload.context_notes,
    )


@router.post("/co-po-mapping/courses/{course_id}/submit", response_model=CourseMatrixRecordDTO)
def post_submit_matrix(
    course_id: str,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_role([UserRole.FACULTY, UserRole.ADMIN, UserRole.HOD])),
) -> CourseMatrixRecordDTO:
    """Validate all 5 blocking checks and transition matrix status Draft -> Submitted."""
    return submit_for_hod_review(db=db, course_id=course_id)


@router.post("/co-po-mapping/courses/{course_id}/approve", response_model=CourseMatrixRecordDTO)
def post_approve_matrix(
    course_id: str,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role([UserRole.HOD, UserRole.ADMIN])),
) -> CourseMatrixRecordDTO:
    """HoD approves and locks a Submitted matrix."""
    return approve_and_lock_matrix(db=db, course_id=course_id, hod_id=user.id)


@router.post("/co-po-mapping/courses/{course_id}/return", response_model=CourseMatrixRecordDTO)
def post_return_matrix(
    course_id: str,
    payload: MatrixReturnRequest,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_role([UserRole.HOD, UserRole.ADMIN])),
) -> CourseMatrixRecordDTO:
    """HoD returns a Submitted/Approved matrix back to Draft with mandatory revision comment."""
    return return_matrix_with_comment(db=db, course_id=course_id, comment=payload.comment)


@router.get("/co-po-mapping/courses/{course_id}/export")
def get_export_matrix(
    course_id: str,
    format: str = Query(default="xlsx"),
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
) -> Response:
    """Export CO-PO/PSO matrix as Excel (.xlsx) or Markdown (.md)."""
    content_bytes, media_type, filename = export_course_matrix(db=db, course_id=course_id, target_format=format)
    return Response(
        content=content_bytes,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

