"""Steps 1, 2, 3, 7 and 8 (plan section 10). Every write returns the whole
paper so the screen can redraw it; coverage is always recomputed in Python."""

from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse, Response

from app.core.flag_reasons import FLAG_REASONS, OTHER, REASON_LABELS
from app.engines.coverage import compute_coverage, leaf_ids
from app.exporters.word import build_docx
from app.ml.tagger import suggest_blooms, suggest_cos
from app.parsers.docx_text import parse_text, parse_upload
from app.schemas.papers import (
    AcceptedFlag,
    ConfirmTagsInput,
    CourseVersion,
    CoverageReportData,
    Paper,
    SetupInput,
    SuggestedQuestion,
    SwitchCourseInput,
    UpdateQuestionInput,
)
from app.services.courses import (
    blank,
    empty_paper,
    get_approved_course,
    get_paper,
    list_approved_courses,
    save_paper,
    switch_paper_course,
)

router = APIRouter(prefix="/papers", tags=["papers"])
courses_router = APIRouter(prefix="/courses", tags=["courses"])

MAX_UPLOAD = 5 * 1024 * 1024


def _out(paper: dict) -> dict:
    return Paper.model_validate(paper).model_dump(by_alias=True)


async def _course_ids(paper: dict) -> set[str]:
    course = await get_approved_course(paper["course_version_id"])
    return {o["co_id"] for o in course["outcomes"]}


def _reopen(paper: dict) -> None:
    """Any change to a final paper makes it a draft again."""
    paper["status"] = "draft"


@courses_router.get("", response_model=list[CourseVersion], response_model_by_alias=True)
async def read_courses():
    return await list_approved_courses()


# ------------------------------------------------------------------ step 1
@router.post("", response_model=Paper, response_model_by_alias=True)
async def create_paper(course_version_id: str, paper_id: Optional[str] = None):
    import uuid

    course = await get_approved_course(course_version_id)
    pid = paper_id or f"paper_{uuid.uuid4().hex[:8]}"
    from app.db.mongo import get_store

    if await get_store().get("question_papers", pid):
        raise HTTPException(409, f"Paper {pid} already exists.")
    paper = empty_paper(pid, course)
    await save_paper(paper)
    return _out(paper)


@router.get("/{paper_id}", response_model=Paper, response_model_by_alias=True)
async def read_paper(paper_id: str):
    return _out(await get_paper(paper_id))


@router.get("/{paper_id}/course", response_model=CourseVersion, response_model_by_alias=True)
async def read_course(paper_id: str):
    paper = await get_paper(paper_id)
    return await get_approved_course(paper["course_version_id"])


@router.put("/{paper_id}/course", response_model=Paper, response_model_by_alias=True)
async def update_paper_course(paper_id: str, body: SwitchCourseInput):
    paper = await switch_paper_course(paper_id, body.course_version_id)
    return _out(paper)


@router.put("/{paper_id}/setup", response_model=Paper, response_model_by_alias=True)
async def setup_paper(paper_id: str, body: SetupInput):
    paper = await get_paper(paper_id)
    known = await _course_ids(paper)

    if not body.cos_tested:
        raise HTTPException(422, "Tick at least one CO for this paper.")
    unknown = [c.co_id for c in body.cos_tested if c.co_id not in known]
    if unknown:
        raise HTTPException(422, f"These COs are not in the approved course: {', '.join(unknown)}.")
    names = [s.name for s in body.sections]
    if len(set(names)) != len(names):
        raise HTTPException(422, "Each section needs a different name.")
    resolved: list[list[int]] = []
    for s in body.sections:
        parts = s.parts or ([s.marks_per_question] if s.marks_per_question else None)
        if not parts:
            raise HTTPException(
                422, f"Section {s.name}: give marks per question, e.g. 10, or 3+2 for sub-parts.")
        if any(p < 1 or p > 100 for p in parts):
            raise HTTPException(422, f"Section {s.name}: each sub-part is worth 1 to 100 marks.")
        if s.or_pairs:
            if s.question_count % 2:
                raise HTTPException(
                    422, f"Section {s.name}: OR pairs need an even number of questions.")
        elif s.attempt < 1 or s.attempt > s.question_count:
            raise HTTPException(
                422, f"Section {s.name}: students must attempt between 1 and {s.question_count} questions.")
        resolved.append(parts)
    attempted = sum(
        (s.question_count // 2 if s.or_pairs else s.attempt) * sum(parts)
        for s, parts in zip(body.sections, resolved)
    )
    if attempted != body.total_marks:
        raise HTTPException(
            422, f"The section marks add up to {attempted}, not the paper total of {body.total_marks}.")
    min_sum = sum(c.min_marks for c in body.cos_tested)
    if min_sum > body.total_marks:
        raise HTTPException(
            422, f"The minimum marks of the ticked COs add up to {min_sum}, "
                 f"which cannot fit in {body.total_marks} marks.")

    questions: dict = {}
    sections: list = []
    n = 1

    def build_question(parts: list[int]):
        """One question: a bare slot id, or a sub-part group like Q1 -> Q1a, Q1b."""
        nonlocal n
        if len(parts) == 1:
            qid = f"Q{n}"
            n += 1
            questions[qid] = blank(parts[0])
            return qid
        label = f"Q{n}"
        ids = []
        for i, m in enumerate(parts):
            qid = f"Q{n}{chr(97 + i)}"
            questions[qid] = blank(m)
            ids.append(qid)
        n += 1
        return {"label": label, "children": ids}

    def _lbl(child) -> str:
        return child if isinstance(child, str) else child["label"]

    for s, parts in zip(body.sections, resolved):
        children = []
        if s.or_pairs:
            for _ in range(s.question_count // 2):
                first, second = build_question(parts), build_question(parts)
                children.append({
                    "label": f"{_lbl(first)} / {_lbl(second)}",
                    "attempt": 1,
                    "children": [first, second],
                })
            attempt = len(children)  # every pair is answered (one side of it)
        else:
            for _ in range(s.question_count):
                children.append(build_question(parts))
            attempt = s.attempt
        sections.append({"name": s.name, "attempt": attempt, "children": children})

    # The same pattern as before keeps the questions. Otherwise start the slots empty.
    if sections == paper["sections"] and \
            {k: v["marks"] for k, v in questions.items()} == \
            {k: v["marks"] for k, v in paper["questions"].items()}:
        questions = paper["questions"]

    paper.update(
        total_marks=body.total_marks,
        cos_tested=[c.model_dump() for c in body.cos_tested],
        sections=sections,
        questions=questions,
    )
    ticked = {c.co_id for c in body.cos_tested}
    paper["accepted_flags"] = [f for f in paper["accepted_flags"] if f["co_id"] in ticked]
    _reopen(paper)
    await save_paper(paper)
    return _out(paper)


# ------------------------------------------------------------------ step 2
@router.post("/{paper_id}/upload", response_model=list[SuggestedQuestion])
async def upload_paper(
    paper_id: str,
    file: Optional[UploadFile] = File(default=None),
    text: Optional[str] = Form(default=None),
):
    paper = await get_paper(paper_id)
    course = await get_approved_course(paper["course_version_id"])

    if file is not None and file.filename:
        data = await file.read()
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "The file is larger than 5 MB.")
        try:
            parsed = parse_upload(file.filename, data)
        except ValueError as exc:
            raise HTTPException(415, str(exc)) from exc
        except Exception as exc:  # corrupt .docx and the like
            raise HTTPException(422, "The file could not be read. Save it again as .docx and retry.") from exc
    elif text and text.strip():
        parsed = parse_text(text)
    else:
        raise HTTPException(422, "Choose a file or paste the questions.")
    if not parsed:
        raise HTTPException(422, "No questions were found. Check that each starts with Q1, 1. or a).")

    # Fit each question into a slot: its printed number if the marks match,
    # otherwise the next free slot with the same marks.
    order = [qid for s in paper["sections"] for qid in leaf_ids(s["children"])]
    free = [qid for qid in order if not paper["questions"][qid].get("tags_confirmed")]
    ticked = [c["co_id"] for c in paper["cos_tested"]]
    out, extra = [], 0
    for p in parsed:
        slot = None
        wanted = f"Q{p.number}" if p.number else None
        if wanted in free and (p.marks is None or paper["questions"][wanted]["marks"] == p.marks):
            slot = wanted
        else:
            slot = next((q for q in free if p.marks is None or paper["questions"][q]["marks"] == p.marks), None)
        if slot:
            free.remove(slot)
            marks = paper["questions"][slot]["marks"] if p.marks is None else p.marks
        else:
            extra += 1
            slot, marks = f"extra_{extra}", p.marks or 0
        if marks < 1:
            marks = 1
        out.append({
            "id": slot,
            "text": p.text,
            "marks": marks,
            "suggested_cos": suggest_cos(p.text, course["outcomes"], ticked),
            "suggested_blooms": suggest_blooms(p.text),
        })
    return out


@router.put("/{paper_id}/tags", response_model=Paper, response_model_by_alias=True)
async def confirm_tags(paper_id: str, body: ConfirmTagsInput):
    paper = await get_paper(paper_id)
    known = await _course_ids(paper)
    for tag in body.tags:
        if tag.co_id not in known:
            raise HTTPException(422, f"{tag.co_id} is not a CO of this course.")
    for tag in body.tags:
        q = paper["questions"].get(tag.id)
        if q is None:
            continue  # extra questions with no slot are not saved
        q.update(text=tag.text, marks=tag.marks, co_id=tag.co_id, blooms_level=tag.blooms_level,
                 tags_confirmed=True, source="uploaded", card=None)
    _reopen(paper)
    await save_paper(paper)
    return _out(paper)


# ------------------------------------------------------------------ step 3
@router.get("/{paper_id}/coverage", response_model=CoverageReportData)
async def coverage(paper_id: str):
    paper = await get_paper(paper_id)
    course = await get_approved_course(paper["course_version_id"])
    return compute_coverage(course, paper)


# ------------------------------------------------------------------ step 7
@router.put("/{paper_id}/questions", response_model=Paper, response_model_by_alias=True)
async def update_question(paper_id: str, body: UpdateQuestionInput):
    paper = await get_paper(paper_id)
    q = paper["questions"].get(body.question_id)
    if q is None:
        raise HTTPException(404, f"Unknown question slot: {body.question_id}")
    if body.patch is None:
        paper["questions"][body.question_id] = blank(q["marks"])
    else:
        patch = body.patch.model_dump(exclude_unset=True)
        if "co_id" in patch and patch["co_id"] not in await _course_ids(paper):
            raise HTTPException(422, f"{patch['co_id']} is not a CO of this course.")
        q.update(patch)
        if not q.get("text") or not q.get("co_id") or not q.get("blooms_level"):
            raise HTTPException(422, "A question needs text, a CO and a Bloom's level.")
        q["tags_confirmed"] = True
    _reopen(paper)
    await save_paper(paper)
    return _out(paper)


@router.post("/{paper_id}/clear", response_model=Paper, response_model_by_alias=True)
async def clear_paper(paper_id: str):
    """'Start with an empty draft': empty every slot but keep the paper pattern."""
    paper = await get_paper(paper_id)
    paper["questions"] = {qid: blank(q["marks"]) for qid, q in paper["questions"].items()}
    paper["accepted_flags"] = []
    _reopen(paper)
    await save_paper(paper)
    return _out(paper)


@router.delete("/{paper_id}/accepted-flags", response_model=Paper, response_model_by_alias=True)
async def unaccept_flag(paper_id: str, co_id: str, flag: str):
    """Undo an accepted flag (the screen's Undo button). An unknown pair changes nothing."""
    paper = await get_paper(paper_id)
    paper["accepted_flags"] = [
        f for f in paper["accepted_flags"] if not (f["co_id"] == co_id and f["flag"] == flag)
    ]
    await save_paper(paper)
    return _out(paper)


@router.put("/{paper_id}/accepted-flags", response_model=Paper, response_model_by_alias=True)
async def accept_flag(paper_id: str, body: AcceptedFlag):
    paper = await get_paper(paper_id)
    if body.reason_code and body.reason_code != OTHER:
        if body.reason_code not in FLAG_REASONS.get(body.flag, []):
            raise HTTPException(422, f"'{body.reason_code}' is not a reason offered for this flag.")
        if not body.reason.strip():
            body.reason = REASON_LABELS[body.reason_code]
    if not body.reason.strip():
        raise HTTPException(422, "Give a reason for accepting this flag.")
    paper["accepted_flags"] = [
        f for f in paper["accepted_flags"] if not (f["co_id"] == body.co_id and f["flag"] == body.flag)
    ] + [body.model_dump()]
    await save_paper(paper)
    return _out(paper)


# ------------------------------------------------------------------ step 8
@router.post("/{paper_id}/approve", response_model=Paper, response_model_by_alias=True)
async def approve(paper_id: str):
    paper = await get_paper(paper_id)
    if not any(q.get("tags_confirmed") and q.get("text") for q in paper["questions"].values()):
        raise HTTPException(422, "Add at least one question before approving.")
    paper["status"] = "final"
    await save_paper(paper)
    return _out(paper)


@router.get("/{paper_id}/export")
async def export(paper_id: str, format: str = Query("json", pattern="^(json|docx)$")):
    paper = await get_paper(paper_id)
    if format == "json":
        rows = [
            {"question_id": qid, "co_id": q["co_id"], "blooms_level": q["blooms_level"], "max_marks": q["marks"]}
            for s in paper["sections"] for qid in leaf_ids(s["children"])
            if (q := paper["questions"][qid]).get("text") and q.get("tags_confirmed")
        ]
        # The screen expects a JSON string it can show and download as-is.
        return JSONResponse(json.dumps({"paper_id": paper["_id"], "status": paper["status"],
                                        "questions": rows}, indent=2))
    course = await get_approved_course(paper["course_version_id"])
    data = build_docx(course, paper, compute_coverage(course, paper))
    return Response(
        data,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{paper["_id"]}.docx"'},
    )
