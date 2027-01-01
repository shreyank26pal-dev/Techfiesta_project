"""Step 5: question options for one CO, justification cards, T1 textbook aligner & usage meter."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas.papers import (
    AlignRequest,
    AssistRequest,
    AssistResult,
    DiagramQuestionRequest,
    JustificationCard,
    OptionsRequest,
    QuestionOption,
)
from app.services.cache import ai_cache
from app.services.courses import bank_for_co, get_approved_course, get_paper
from app.services.diagrams import generate_diagram_question
from app.services.generator import align_textbook_question, assist_question, card_for, make_options
from app.services.llm import LLMError

router = APIRouter(prefix="/factory", tags=["factory"])
usage_router = APIRouter(tags=["usage"])


@router.post("/options", response_model=list[QuestionOption])
async def options(body: OptionsRequest):
    paper = await get_paper(body.paper_id)
    course = await get_approved_course(paper["course_version_id"])
    co = next((o for o in course["outcomes"] if o["co_id"] == body.co_id), None)
    if co is None:
        raise HTTPException(422, f"{body.co_id} is not a CO of this course.")
    if body.blooms_level:
        # Prompts, option labels, level warnings and cards all read co["blooms_level"],
        # so one override makes the requested level apply everywhere.
        co = {**co, "blooms_level": body.blooms_level}
    paper_texts = [q["text"] for q in paper["questions"].values() if q.get("text")]
    bank = await bank_for_co(course["_id"], body.co_id)
    try:
        return await make_options(
            course,
            co,
            body.marks,
            bank,
            paper_texts,
            body.rejected,
            body.teacher_prompt,
            regenerate=body.regenerate,
            paper_id=body.paper_id,
        )
    except LLMError as exc:
        raise HTTPException(503, str(exc)) from exc


@router.get("/options/{option_id}/card", response_model=JustificationCard)
async def card(option_id: str):
    try:
        return await card_for(option_id)
    except LLMError as exc:
        raise HTTPException(503, f"The reason could not be written. Regenerate this option. ({exc})") from exc


@router.post("/align")
async def align(body: AlignRequest):
    paper = await get_paper(body.paper_id)
    course = await get_approved_course(paper["course_version_id"])
    co = next((o for o in course["outcomes"] if o["co_id"] == body.co_id), None)
    if co is None:
        raise HTTPException(422, f"{body.co_id} is not a CO of this course.")
    try:
        return await align_textbook_question(
            course, co, body.book_question, body.marks, paper_id=body.paper_id
        )
    except LLMError as exc:
        raise HTTPException(503, str(exc)) from exc


@router.post("/diagram-question", response_model=QuestionOption)
async def diagram_question(body: DiagramQuestionRequest):
    """Create a question with a generated technical diagram ('describe') or
    assign SymPy-verified solvable parameters to an uploaded complex diagram ('upload').
    """
    paper = await get_paper(body.paper_id)
    course = await get_approved_course(paper["course_version_id"])
    co = next((o for o in course["outcomes"] if o["co_id"] == body.co_id), None)
    if co is None:
        raise HTTPException(422, f"{body.co_id} is not a CO of this course.")
    level = body.blooms_level or co["blooms_level"]
    try:
        return await generate_diagram_question(
            course=course,
            co=co,
            marks=body.marks,
            blooms_level=level,
            mode=body.mode,
            description=body.description,
            uploaded_image_data_url=body.uploaded_image_data_url,
            paper_id=body.paper_id,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(503, str(exc)) from exc


@usage_router.get("/usage")
async def usage():
    """T1 Cost meter (plan sections 8, 10, 12)."""
    return ai_cache.meter.summary()


@router.post("/assist", response_model=AssistResult)
async def assist(body: AssistRequest):
    """Question assistant: apply one plain-language instruction to one question.

    Returns a suggestion only; the screen saves it if the teacher clicks "Use this".
    """
    paper = await get_paper(body.paper_id)
    course = await get_approved_course(paper["course_version_id"])
    co = None
    if body.co_id:
        co = next((o for o in course["outcomes"] if o["co_id"] == body.co_id), None)
        if co is None:
            raise HTTPException(422, f"{body.co_id} is not a CO of this course.")
    try:
        return await assist_question(
            body.text,
            body.instruction,
            co,
            body.marks,
            body.blooms_level,
            [t.model_dump() for t in body.history],
        )
    except LLMError as exc:
        raise HTTPException(503, f"The assistant could not answer: {exc}") from exc
