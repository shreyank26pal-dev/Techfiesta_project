"""Step 5: question options for one CO (plan section 6).

Local first:
- new questions  -> our fine-tuned Qwen (QUESTION_MODEL), prompt 1
- bank rewrites and justification cards -> normal Qwen (CARD_MODEL)
Gemini (one call that does everything) only when Ollama is down, too slow,
or Qwen's answer fails the checks twice in a row.

Options are returned before their cards; the screen asks for each card with
GET /factory/options/{id}/card, so the teacher reads questions sooner.
"""

from __future__ import annotations

import asyncio
import difflib
import re
import uuid
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.core.settings import settings
from app.db.mongo import get_store
from app.ml.tagger import suggest_blooms
from app.schemas.papers import JustificationCard
from app.services.llm import LLMError, gemini_available, gemini_json, ollama_chat

BLOOM = {1: "Remember", 2: "Understand", 3: "Apply", 4: "Analyze", 5: "Evaluate", 6: "Create"}
OPTIONS = "factory_options"


# ---------------------------------------------------------------- prompts
def prompt_new(course: dict, co: dict, marks: int) -> str:
    """Prompt 1. Must stay identical to the training layout (plan section 7)."""
    return (
        f"Course: {course['course_title']}\n"
        f"CO: {co['co_id']} - {co['statement']}\n"
        f"Bloom's level: {BLOOM[co['blooms_level']]}\n"
        f"Marks: {marks}\n"
        f"Syllabus topics: {', '.join(co['topics'])}\n"
        f"Write one exam question."
    )


def prompt_modify(course: dict, co: dict, marks: int, question: str) -> str:
    return (
        "You rewrite exam questions for engineering courses.\n\n"
        f"Course: {course['course_title']}\n"
        f"CO: {co['co_id']} - {co['statement']}\n"
        f"Bloom's level: {BLOOM[co['blooms_level']]}\n"
        f"Marks: {marks}\n"
        f"Syllabus topics: {', '.join(co['topics'])}\n"
        f"Question: {question}\n\n"
        "Rewrite the question so it tests this CO at this Bloom's level and suits "
        "the marks, in the short style of a university exam paper. Reply with the "
        "rewritten question only."
    )


def prompt_card(co: dict, marks: int, question: str) -> str:
    """Prompt 2."""
    return (
        "You review exam questions for engineering courses.\n\n"
        f"CO: {co['co_id']} - {co['statement']}\n"
        f"Bloom's level: {BLOOM[co['blooms_level']]}\n"
        f"Marks: {marks}\n"
        f"Question: {question}\n\n"
        f"Give the reason it tests this CO, a marking scheme that adds up to {marks},\n"
        "and a short model answer.\n"
        "Reply only with JSON in the given format."
    )


def prompt_gemini(course, co, marks, bank, rejected, teacher_prompt, n_new) -> str:
    bank_txt = "\n".join(f"- [{b['_id']}] {b['text']}" for b in bank) or "(none)"
    rej_txt = "\n".join(f"- {r}" for r in rejected) or "(none)"
    return (
        "You write exam questions for engineering courses.\n\n"
        f"Course: {course['course_title']}\n"
        f"CO: {co['co_id']} - {co['statement']}\n"
        f"Bloom's level: {BLOOM[co['blooms_level']]}\n"
        f"Marks: {marks}\n"
        f"Syllabus topics: {', '.join(co['topics'])}\n"
        f"Teacher's request (may be empty): {teacher_prompt}\n"
        f"Bank questions for this CO (may be empty):\n{bank_txt}\n"
        f"Do not repeat or reword:\n{rej_txt}\n\n"
        f"Modify up to {min(1, len(bank))} bank questions if any are given, and write {n_new} new questions.\n"
        "Test only this CO, at this Bloom's level, using only the syllabus topics.\n"
        f"The marking scheme must add up to {marks}.\n"
        "Also return the first listed bank question unchanged, with source \"bank\" and its own card.\n"
        "Write questions in the short, direct style of an Indian university exam paper.\n"
        "Reply only with JSON in the given format."
    )


# ---------------------------------------------------------------- schemas for LLM JSON
class _Point(BaseModel):
    point: str
    marks: float


class CardOut(BaseModel):
    reason: str
    marking_scheme: list[_Point] = Field(min_length=1)
    model_answer: str


class GeminiOption(BaseModel):
    source: str  # "new" | "modified" | "bank"
    bank_question_id: Optional[str] = None
    text: str
    reason: str
    marking_scheme: list[_Point]
    model_answer: str


class GeminiOptions(BaseModel):
    options: list[GeminiOption]


# ---------------------------------------------------------------- checks
def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", t.lower()).strip()


def too_similar(text: str, others: list[str], cutoff: float = 0.85) -> bool:
    a = _norm(text)
    return any(difflib.SequenceMatcher(None, a, _norm(o)).ratio() >= cutoff for o in others if o)


def clean_question(raw: str) -> str:
    text = raw.strip().strip('"').strip()
    text = re.sub(r"^(question|q)\s*[:.]\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*[\[(]\s*\d{1,2}\s*(marks?|m)?\s*[\])]\s*$", "", text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip()


def check_question(text: str, avoid: list[str]) -> Optional[str]:
    """The step 5 'must have' checks. Returns the problem, or None if fine."""
    if len(text) < 15:
        return "too short"
    if len(text) > 700:
        return "too long"
    if any(tag in text for tag in ("[INST]", "<|", "Course:", "Syllabus topics:")):
        return "prompt leaked into the answer"
    if too_similar(text, avoid):
        return "repeats an existing or rejected question"
    return None


def level_warnings(text: str, co_level: int) -> list[str]:
    guess = suggest_blooms(text)
    return ["Check the level"] if abs(guess - co_level) >= 2 else []


def fix_scheme(card: dict[str, Any], marks: int) -> dict[str, Any]:
    """Make the marking scheme add up to the question's marks (plan step 5)."""
    pts = card["marking_scheme"]
    total = sum(p["marks"] for p in pts)
    if pts and total != marks:
        if total > 0:
            scaled = [round(p["marks"] * marks / total * 2) / 2 for p in pts]  # half marks
            scaled[-1] = round(marks - sum(scaled[:-1]), 1)
            if scaled[-1] < 0:
                scaled = [marks] + [0] * (len(pts) - 1)
        else:
            scaled = [marks] + [0] * (len(pts) - 1)
        for p, m in zip(pts, scaled):
            p["marks"] = int(m) if float(m).is_integer() else m
    return card


# ---------------------------------------------------------------- local (Ollama)
async def _new_question(course, co, marks, avoid) -> str:
    """Fine-tuned Qwen; one retry when the checks fail."""
    msgs = []
    if settings.question_system_prompt:
        msgs.append({"role": "system", "content": settings.question_system_prompt})
    msgs.append({"role": "user", "content": prompt_new(course, co, marks)})
    problem = "no answer"
    for _ in range(2):
        text = clean_question(await ollama_chat(settings.question_model, msgs, max_tokens=250))
        problem = check_question(text, avoid)
        if problem is None:
            return text
    raise LLMError(f"Question model failed the checks twice ({problem}).")


async def _modify(course, co, marks, question, avoid) -> str:
    msgs = [{"role": "user", "content": prompt_modify(course, co, marks, question)}]
    for _ in range(2):
        text = clean_question(await ollama_chat(settings.card_model, msgs, max_tokens=250))
        if check_question(text, [a for a in avoid if a != question]) is None:
            return text
    raise LLMError("Rewrite failed the checks twice.")


async def local_card(co, marks, question) -> dict[str, Any]:
    msgs = [{"role": "user", "content": prompt_card(co, marks, question)}]
    last = None
    for _ in range(2):
        raw = await ollama_chat(settings.card_model, msgs, json_schema=CardOut.model_json_schema(),
                                temperature=0.3, max_tokens=700)
        try:
            return fix_scheme(CardOut.model_validate_json(raw).model_dump(), marks)
        except ValueError as exc:  # broken JSON: retry once (plan step 5)
            last = exc
    raise LLMError(f"Card JSON broken twice: {last}")


def _option(source, text, marks, co, written_by, bank_id=None, card=None) -> dict[str, Any]:
    return {
        "option_id": f"opt_{uuid.uuid4().hex[:10]}",
        "source": source,
        "bank_question_id": bank_id,
        "text": text,
        "marks": marks,
        "co_id": co["co_id"],
        "blooms_level": co["blooms_level"],
        "written_by": written_by,
        "card": card,
        "warnings": level_warnings(text, co["blooms_level"]),
    }


async def _local_options(course, co, marks, bank, avoid, n_new) -> list[dict[str, Any]]:
    finetuned = settings.question_model != settings.card_model
    new_by = "qwen-finetuned" if finetuned else "qwen"
    options = []
    # Ollama on a laptop runs one request at a time, so go in order.
    for _ in range(n_new):
        text = await _new_question(course, co, marks, avoid)
        avoid.append(text)
        options.append(_option("new", text, marks, co, new_by))
    if bank:
        options.append(_option("bank", bank[0]["text"], marks, co, "qwen", bank[0]["_id"]))
        src = bank[1] if len(bank) > 1 else bank[0]
        text = await _modify(course, co, marks, src["text"], avoid)
        options.append(_option("modified", text, marks, co, "qwen", src["_id"]))
    return options


# ---------------------------------------------------------------- fallback (Gemini)
async def _gemini_options(course, co, marks, bank, rejected, teacher_prompt, n_new):
    out: GeminiOptions = await gemini_json(
        prompt_gemini(course, co, marks, bank[:2], rejected, teacher_prompt, n_new), GeminiOptions)
    bank_ids = {b["_id"] for b in bank}
    options = []
    for o in out.options:
        source = o.source if o.source in {"new", "modified", "bank"} else "new"
        bank_id = o.bank_question_id if o.bank_question_id in bank_ids else None
        if source != "new" and bank_id is None:
            source = "new"
        card = fix_scheme({"reason": o.reason, "marking_scheme": [p.model_dump() for p in o.marking_scheme],
                           "model_answer": o.model_answer}, marks)
        options.append(_option(source, clean_question(o.text), marks, co, "gemini", bank_id, card))
    return options


# ---------------------------------------------------------------- entry points
async def make_options(course, co, marks, bank, paper_texts, rejected, teacher_prompt="") -> list[dict]:
    avoid = list(rejected) + list(paper_texts)
    usable_bank = [b for b in bank if not too_similar(b["text"], avoid)]
    n_new = settings.new_questions_per_request
    try:
        if teacher_prompt:
            raise LLMError("Teacher prompts go to the general model.")  # T1: not trained on requests
        options = await asyncio.wait_for(
            _local_options(course, co, marks, usable_bank, avoid, n_new),
            timeout=settings.llm_timeout_s * (n_new + 2),
        )
    except (LLMError, asyncio.TimeoutError) as local_exc:
        if not gemini_available():
            raise LLMError(
                f"The local model did not answer: {str(local_exc).rstrip('.')}. Start Ollama, or turn on the Gemini fallback."
            ) from local_exc
        options = await _gemini_options(course, co, marks, usable_bank, rejected, teacher_prompt, n_new)

    store = get_store()
    for o in options:
        await store.put(OPTIONS, {"_id": o["option_id"], "co": co, **o})
    return options


async def card_for(option_id: str) -> dict[str, Any]:
    store = get_store()
    saved = await store.get(OPTIONS, option_id)
    if not saved:
        raise LLMError("This option has expired. Regenerate the options.")
    if saved.get("card"):
        return saved["card"]
    try:
        card = await local_card(saved["co"], saved["marks"], saved["text"])
    except LLMError:
        if not gemini_available():
            raise
        out: CardOut = await gemini_json(prompt_card(saved["co"], saved["marks"], saved["text"]), CardOut)
        card = fix_scheme(out.model_dump(), saved["marks"])
    JustificationCard.model_validate(card)
    saved["card"] = card
    await store.put(OPTIONS, saved)
    return card
