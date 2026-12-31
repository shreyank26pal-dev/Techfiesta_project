"""Step 5: question options for one CO (plan section 6) & T1 textbook question fixer.

Local first:
- new questions  -> our fine-tuned Qwen (QUESTION_MODEL), prompt 1
- bank rewrites, custom teacher prompts, and justification cards -> normal Qwen (CARD_MODEL)
Gemini (one call that does everything) only when Ollama is down, too slow,
or Qwen's answer fails the checks twice in a row.

Options are returned before their cards; the screen asks for each card with
GET /factory/options/{id}/card, so the teacher reads questions sooner.
"""

from __future__ import annotations

import asyncio
import logging
import difflib
import re
import uuid
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.core.settings import settings
from app.db.mongo import get_store
from app.ml.repeats import best_similarity, find_past_paper_repeat, training_copy_guard
from app.ml.tagger import suggest_blooms, suggest_cos
from app.schemas.papers import JustificationCard
from app.services.cache import ai_cache
from app.services.llm import LLMError, gemini_available, gemini_json, ollama_chat

log = logging.getLogger("uvicorn.error")
_card_lock = asyncio.Lock()
BLOOM = {1: "Remember", 2: "Understand", 3: "Apply", 4: "Analyze", 5: "Evaluate", 6: "Create"}
OPTIONS = "factory_options"
CACHE_COLL = "ai_cache"


# ---------------------------------------------------------------- prompts
# Typical command verbs per level: small models follow these far better than
# the level name alone, which is what made every CO come out at one level.
BLOOM_VERBS = {
    1: "define, list, state, name",
    2: "explain, describe, summarise, illustrate with an example",
    3: "apply, solve, compute, calculate for given data",
    4: "analyse, compare, differentiate, examine",
    5: "evaluate, justify, critique, recommend with reasons",
    6: "design, develop, propose, construct",
}


def level_line(level: int) -> str:
    return f"Bloom's level: {BLOOM[level]} (use a verb like: {BLOOM_VERBS[level]})\n"


def prompt_new(course: dict, co: dict, marks: int) -> str:
    """Prompt 1. The verb hint after the level was added once the team locked
    plain qwen3.5:4b (no fine-tune); if a fine-tuned model is used again,
    retrain with this layout or drop the hint."""
    return (
        f"Course: {course['course_title']}\n"
        f"CO: {co['co_id']} - {co['statement']}\n"
        f"{level_line(co['blooms_level'])}"
        f"Marks: {marks}\n"
        f"Syllabus topics: {', '.join(co['topics'])}\n"
        f"Write one exam question."
    )


def prompt_modify(course: dict, co: dict, marks: int, question: str, teacher_prompt: str = "") -> str:
    extra = f"\nTeacher's request: {teacher_prompt}" if teacher_prompt else ""
    return (
        "You rewrite exam questions for engineering courses.\n\n"
        f"Course: {course['course_title']}\n"
        f"CO: {co['co_id']} - {co['statement']}\n"
        f"{level_line(co['blooms_level'])}"
        f"Marks: {marks}\n"
        f"Syllabus topics: {', '.join(co['topics'])}\n"
        f"Question: {question}{extra}\n\n"
        "Rewrite the question so it tests this CO at this Bloom's level and suits "
        "the marks, in the short style of a university exam paper. Reply with the "
        "rewritten question only."
    )


def prompt_card(co: dict, marks: int, question: str) -> str:
    """Prompt 2 (tuned concise so CPU laptop cards finish in ~20s, well under 60s)."""
    return (
        "You review exam questions for engineering courses.\n\n"
        f"CO: {co['co_id']} - {co['statement']}\n"
        f"Bloom's level: {BLOOM[co['blooms_level']]}\n"
        f"Marks: {marks}\n"
        f"Question: {question}\n\n"
        f"Give a 1-sentence reason it tests this CO, a concise 2-3 point marking scheme that adds up to {marks},\n"
        "and a short model answer (under 40 words).\n"
        "Reply only with JSON in the given format."
    )


def prompt_gemini(course, co, marks, bank, rejected, teacher_prompt, n_new) -> str:
    bank_txt = "\n".join(f"- [{b['_id']}] {b['text']}" for b in bank) or "(none)"
    rej_txt = "\n".join(f"- {r}" for r in rejected) or "(none)"
    return (
        "You write exam questions for engineering courses.\n\n"
        f"Course: {course['course_title']}\n"
        f"CO: {co['co_id']} - {co['statement']}\n"
        f"{level_line(co['blooms_level'])}"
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
    valid = [o for o in others if o]
    if not valid:
        return False
    a = _norm(text)
    if any(difflib.SequenceMatcher(None, a, _norm(o)).ratio() >= cutoff for o in valid):
        return True
    score, _ = best_similarity(text, valid)
    return score >= max(cutoff, 0.88)


def clean_question(raw: str) -> str:
    text = raw.strip().strip('"').strip("*").strip()
    text = re.sub(r"^(question|q)\s*[:.]\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*[\[(]\s*\d{1,2}\s*(marks?|m)?\s*[\])]\s*$", "", text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip()


def check_question(text: str, avoid: list[str], check_training: bool = True) -> Optional[str]:
    """The step 5 'must have' checks. Returns the problem, or None if fine."""
    if len(text) < 15:
        return "too short"
    if len(text) > 700:
        return "too long"
    if any(tag in text for tag in ("[INST]", "<|", "Course:", "Syllabus topics:")):
        return "prompt leaked into the answer"
    if too_similar(text, avoid):
        return "repeats an existing or rejected question"
    if check_training and training_copy_guard.is_near_copy(text):
        return "near copy of a training question"
    return None


def option_warnings(
    text: str,
    co_level: int,
    past_papers: list[dict[str, Any]] | None = None,
) -> list[str]:
    warnings: list[str] = []
    guess = suggest_blooms(text)
    if abs(guess - co_level) >= 2:
        warnings.append("Check the level")
    if past_papers:
        rep = find_past_paper_repeat(text, past_papers)
        if rep:
            warnings.append(rep)
    return warnings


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
async def _new_question(course, co, marks, avoid, teacher_prompt: str = "", temp: float = 0.65) -> str:
    """Fine-tuned Qwen (or CARD_MODEL when teacher_prompt is supplied); one retry when checks fail."""
    finetuned = settings.question_model != settings.card_model
    target_model = settings.card_model if teacher_prompt else settings.question_model
    p1 = prompt_new(course, co, marks)
    if teacher_prompt:
        p1 += f"\nTeacher's request: {teacher_prompt}\nKeep it concise (single exam question, no preamble)."
    elif not finetuned:
        p1 += "\nKeep it concise (2-4 lines, single exam question, no preamble)."

    msgs = []
    if settings.question_system_prompt and not teacher_prompt:
        msgs.append({"role": "system", "content": settings.question_system_prompt})
    msgs.append({"role": "user", "content": p1})
    problem = "no answer"
    for attempt in range(2):
        text = clean_question(
            await ollama_chat(
                target_model,
                msgs,
                temperature=min(0.9, temp + 0.1 * attempt),
                max_tokens=160,
            )
        )
        problem = check_question(text, avoid)
        if problem is None:
            return text
    raise LLMError(f"Question model failed the checks twice ({problem}).")


async def _modify(course, co, marks, question, avoid, teacher_prompt: str = "") -> str:
    msgs = [{"role": "user", "content": prompt_modify(course, co, marks, question, teacher_prompt)}]
    problem, text = "no answer", ""
    for _ in range(2):
        text = clean_question(await ollama_chat(settings.card_model, msgs, max_tokens=180))
        problem = check_question(text, [a for a in avoid if a != question], check_training=False)
        if problem is None:
            return text
    raise LLMError(f"Rewrite failed the checks twice ({problem}): {text[:120]!r}")


async def local_card(co, marks, question) -> dict[str, Any]:
    msgs = [{"role": "user", "content": prompt_card(co, marks, question)}]
    last = None
    for _ in range(2):
        raw = await ollama_chat(
            settings.card_model,
            msgs,
            json_schema=CardOut.model_json_schema(),
            temperature=0.3,
            max_tokens=700,  # 280 cut long cards off mid-JSON
        )
        try:
            return fix_scheme(CardOut.model_validate_json(raw).model_dump(), marks)
        except ValueError as exc:  # broken JSON: retry once (plan step 5)
            last = exc
    raise LLMError(f"Card JSON broken twice: {last}")


def _option(
    source,
    text,
    marks,
    co,
    written_by,
    bank_id=None,
    card=None,
    past_papers: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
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
        "warnings": option_warnings(text, co["blooms_level"], past_papers=past_papers),
    }


async def _local_options(
    course,
    co,
    marks,
    bank,
    avoid,
    n_new,
    teacher_prompt: str = "",
    past_papers: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    finetuned = (settings.question_model != settings.card_model) and not teacher_prompt
    new_by = "qwen-finetuned" if finetuned else "qwen"
    options = []
    temps = [0.45, 0.65, 0.80]
    # Ollama on a laptop runs one request at a time, so go in order (all new questions first).
    # One bad answer only drops that option; we fail only if nothing worked.
    problems: list[str] = []
    for idx in range(n_new):
        try:
            text = await _new_question(
                course,
                co,
                marks,
                avoid,
                teacher_prompt=teacher_prompt,
                temp=temps[idx % len(temps)],
            )
        except LLMError as exc:
            if "not reachable" in str(exc) or "answered" in str(exc):
                raise  # Ollama itself is down: let the fallback take over
            problems.append(f"new question {idx + 1}: {exc}")
            continue
        avoid.append(text)
        options.append(_option("new", text, marks, co, new_by, past_papers=past_papers))
    if bank:
        options.append(
            _option("bank", bank[0]["text"], marks, co, "qwen", bank[0]["_id"], past_papers=past_papers)
        )
        src = bank[1] if len(bank) > 1 else bank[0]
        try:
            text = await _modify(course, co, marks, src["text"], avoid, teacher_prompt=teacher_prompt)
            options.append(_option("modified", text, marks, co, "qwen", src["_id"], past_papers=past_papers))
        except LLMError as exc:
            if "not reachable" in str(exc) or "answered" in str(exc):
                raise
            problems.append(f"rewrite: {exc}")
    for p in problems:
        log.warning("Option skipped: %s", p)
    if not any(o["source"] != "bank" for o in options):
        raise LLMError("; ".join(problems) or "No options were written.")
    return options


# ---------------------------------------------------------------- fallback (Gemini)
async def _gemini_options(
    course,
    co,
    marks,
    bank,
    rejected,
    teacher_prompt,
    n_new,
    past_papers: list[dict[str, Any]] | None = None,
    paper_id: str | None = None,
):
    out: GeminiOptions = await gemini_json(
        prompt_gemini(course, co, marks, bank[:2], rejected, teacher_prompt, n_new),
        GeminiOptions,
        paper_id=paper_id,
    )
    bank_ids = {b["_id"] for b in bank}
    options = []
    for o in out.options:
        source = o.source if o.source in {"new", "modified", "bank"} else "new"
        bank_id = o.bank_question_id if o.bank_question_id in bank_ids else None
        if source != "new" and bank_id is None:
            source = "new"
        card = fix_scheme(
            {
                "reason": o.reason,
                "marking_scheme": [p.model_dump() for p in o.marking_scheme],
                "model_answer": o.model_answer,
            },
            marks,
        )
        options.append(
            _option(
                source,
                clean_question(o.text),
                marks,
                co,
                "gemini",
                bank_id,
                card,
                past_papers=past_papers,
            )
        )
    return options


# ---------------------------------------------------------------- entry points
async def make_options(
    course,
    co,
    marks,
    bank,
    paper_texts,
    rejected,
    teacher_prompt="",
    *,
    regenerate: bool = False,
    paper_id: str | None = None,
) -> list[dict]:
    store = get_store()
    past_papers = [b for b in bank if b.get("kind") == "past_paper"]
    normal_bank = [b for b in bank if b.get("kind") != "past_paper"]
    # Sort matching bank items by closest Bloom's level first (plan step 5.1)
    normal_bank.sort(
        key=lambda b: abs(int(b.get("blooms_level") or co["blooms_level"]) - co["blooms_level"])
    )

    avoid = list(rejected) + list(paper_texts)
    usable_bank = [b for b in normal_bank if not too_similar(b["text"], avoid)]
    n_new = settings.new_questions_per_request

    cache_key = ai_cache.make_key(
        {
            "course_id": course.get("_id"),
            "co_id": co["co_id"],
            "blooms_level": co["blooms_level"],
            "marks": marks,
            "prompt": teacher_prompt,
            "paper_texts": sorted(paper_texts),
            "bank_ids": [b.get("_id") for b in usable_bank[:5]],
            "model": settings.question_model,
        }
    )
    if not regenerate and not rejected:
        saved_cache = await store.get(CACHE_COLL, cache_key)
        if saved_cache and saved_cache.get("options"):
            ai_cache.meter.cache_hits += 1
            for o in saved_cache["options"]:
                await store.put(OPTIONS, {"_id": o["option_id"], "co": co, **o})
            return saved_cache["options"]

    try:
        options = await asyncio.wait_for(
            _local_options(
                course,
                co,
                marks,
                usable_bank[:5],
                avoid,
                n_new,
                teacher_prompt=teacher_prompt,
                past_papers=past_papers,
            ),
            timeout=settings.llm_timeout_s * (n_new + 2),
        )
    except (LLMError, asyncio.TimeoutError) as local_exc:
        ai_cache.meter.fallback_triggers += 1
        if not gemini_available():
            raise LLMError(
                f"The local model did not answer: {str(local_exc).rstrip('.')}. Start Ollama, or turn on the Gemini fallback."
            ) from local_exc
        options = await _gemini_options(
            course,
            co,
            marks,
            usable_bank[:5],
            rejected,
            teacher_prompt,
            n_new,
            past_papers=past_papers,
            paper_id=paper_id,
        )

    for o in options:
        await store.put(OPTIONS, {"_id": o["option_id"], "co": co, **o})
    if options and not regenerate and not rejected:
        await store.put(CACHE_COLL, {"_id": cache_key, "options": options})
    return options


async def card_for(option_id: str) -> dict[str, Any]:
    store = get_store()
    saved = await store.get(OPTIONS, option_id)
    if not saved:
        raise LLMError("This option has expired. Regenerate the options.")
    if saved.get("card"):
        return saved["card"]
    try:
        # The screen asks for every card at once, but a laptop runs one Ollama
        # request at a time. Queue them here so each gets its full timeout.
        async with _card_lock:
            card = await local_card(saved["co"], saved["marks"], saved["text"])
    except LLMError as exc:
        log.warning("Card failed for %s: %s", option_id, exc)
        ai_cache.meter.fallback_triggers += 1
        if not gemini_available():
            raise
        out: CardOut = await gemini_json(prompt_card(saved["co"], saved["marks"], saved["text"]), CardOut)
        card = fix_scheme(out.model_dump(), saved["marks"])
    JustificationCard.model_validate(card)
    saved["card"] = card
    await store.put(OPTIONS, saved)
    return card


async def align_textbook_question(
    course: dict[str, Any],
    co: dict[str, Any],
    book_question: str,
    marks: int,
    paper_id: str | None = None,
) -> dict[str, Any]:
    """T1 (6.3) Textbook question fixer: diagnoses topic/Bloom's mismatch and rewrites."""
    outcomes = course["outcomes"]
    guessed_cos = suggest_cos(book_question, outcomes)
    guessed_blooms = suggest_blooms(book_question)

    issues: list[str] = []
    if guessed_cos and guessed_cos[0] != co["co_id"]:
        issues.append(f"Topic matches {guessed_cos[0]} closer than target {co['co_id']}.")
    if guessed_blooms != co["blooms_level"]:
        issues.append(
            f"Bloom's level is L{guessed_blooms} ({BLOOM[guessed_blooms]}), "
            f"target is L{co['blooms_level']} ({BLOOM[co['blooms_level']]})."
        )
    if not issues:
        issues.append("Topic and Bloom's level align; refined to match marks and exam style.")

    synthetic_bank = [
        {
            "_id": "book_input",
            "text": book_question,
            "co_id": co["co_id"],
            "blooms_level": guessed_blooms,
            "marks": marks,
        }
    ]
    options = await make_options(
        course,
        co,
        marks,
        synthetic_bank,
        paper_texts=[],
        rejected=[],
        regenerate=True,
        paper_id=paper_id,
    )
    rewrites = [o for o in options if o["source"] in {"modified", "new"}]
    return {
        "original_question": book_question,
        "detected_cos": guessed_cos,
        "detected_blooms": guessed_blooms,
        "target_co_id": co["co_id"],
        "target_blooms": co["blooms_level"],
        "issues": issues,
        "options": rewrites,
    }



# ---------------------------------------------------------------- question assistant
ASSIST_SYSTEM = (
    "You help a university teacher edit one exam question at a time. "
    "Apply the teacher's instruction to the current question and nothing more. "
    "Unless the instruction says otherwise, keep the same topic, course outcome, "
    "marks and difficulty, and keep the short, direct style of an Indian university "
    "exam paper. Reply with the edited question only: no preface, no answer, no marks."
)


def prompt_assist(text: str, instruction: str, co: dict | None, marks: int | None, level: int | None) -> str:
    lines = []
    if co:
        lines.append(f"CO: {co['co_id']} - {co['statement']}")
    if level:
        lines.append(level_line(level).strip())
    if marks:
        lines.append(f"Marks: {marks}")
    lines.append(f"Current question: {text}")
    lines.append(f"Teacher's instruction: {instruction}")
    return "\n".join(lines)


class _AssistOut(BaseModel):
    text: str


async def assist_question(
    text: str,
    instruction: str,
    co: dict | None,
    marks: int | None,
    level: int | None,
    history: list[dict[str, str]],
) -> dict[str, Any]:
    """Rewrite one question per the teacher's instruction (normal Qwen, Gemini if down).

    Earlier turns go in as chat history, so "shorter still" or "undo the numbers"
    refer to the last version. Nothing is saved: the teacher decides.
    """
    msgs: list[dict[str, str]] = [{"role": "system", "content": ASSIST_SYSTEM}]
    first = history[0]["text"] if history else text
    for turn in history[-4:]:  # keep the prompt short on a CPU
        msgs.append({"role": "user", "content": f"Teacher's instruction: {turn['instruction']}"})
        msgs.append({"role": "assistant", "content": turn["text"]})
    msgs.append({"role": "user", "content": prompt_assist(text, instruction, co, marks, level)})

    written_by = "qwen"
    problem, out = "no answer", ""
    try:
        for _ in range(2):
            out = clean_question(await ollama_chat(settings.card_model, msgs, temperature=0.4, max_tokens=250))
            problem = check_question(out, [], check_training=False)
            if problem is None:
                break
        else:
            raise LLMError(f"Edit failed the checks twice ({problem}).")
    except LLMError as exc:
        log.warning("Assistant fell back: %s", exc)
        if not gemini_available():
            raise
        plain = ASSIST_SYSTEM + "\n\n" + prompt_assist(text, instruction, co, marks, level)
        res: _AssistOut = await gemini_json(plain, _AssistOut)
        out, written_by = clean_question(res.text), "gemini"
        if check_question(out, [], check_training=False):
            raise LLMError("The edited question did not pass the checks. Try rewording the instruction.")

    guess = suggest_blooms(out)
    warnings = []
    if level and abs(guess - level) >= 2:
        warnings.append("Check the level")
    if _norm(out) == _norm(text):
        warnings.append("No change was made. Try a more specific instruction.")
    if first and len(out) > 2.5 * max(len(first), 40):
        warnings.append("Much longer than the original. Check it still suits the marks.")
    return {"text": out, "suggested_blooms": guess, "warnings": warnings, "written_by": written_by}
