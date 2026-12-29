"""Step 5: question options for one CO, and their justification cards."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas.papers import JustificationCard, OptionsRequest, QuestionOption
from app.services.courses import bank_for_co, get_approved_course, get_paper
from app.services.generator import card_for, make_options
from app.services.llm import LLMError

router = APIRouter(prefix="/factory", tags=["factory"])


@router.post("/options", response_model=list[QuestionOption])
async def options(body: OptionsRequest):
    paper = await get_paper(body.paper_id)
    course = await get_approved_course(paper["course_version_id"])
    co = next((o for o in course["outcomes"] if o["co_id"] == body.co_id), None)
    if co is None:
        raise HTTPException(422, f"{body.co_id} is not a CO of this course.")
    paper_texts = [q["text"] for q in paper["questions"].values() if q.get("text")]
    bank = await bank_for_co(course["_id"], body.co_id)
    try:
        return await make_options(course, co, body.marks, bank, paper_texts, body.rejected, body.teacher_prompt)
    except LLMError as exc:
        raise HTTPException(503, str(exc)) from exc


@router.get("/options/{option_id}/card", response_model=JustificationCard)
async def card(option_id: str):
    try:
        return await card_for(option_id)
    except LLMError as exc:
        raise HTTPException(503, f"The reason could not be written. Regenerate this option. ({exc})") from exc
