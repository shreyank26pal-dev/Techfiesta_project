"""The only place feature 2 reads COs and the question bank from.
Until feature 1 is connected, they come from data/*.json on first use."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from app.db.mongo import get_store

DATA = Path(__file__).resolve().parents[1] / "data"
DEFAULT_PAPER_ID = "paper_001"


async def seed() -> None:
    """Load the sample course, bank and an empty paper_001 if missing."""
    store = get_store()
    course = json.loads((DATA / "sample_course.json").read_text(encoding="utf-8"))
    if not await store.get("course_versions", course["_id"]):
        await store.put("course_versions", course)
    if not await store.find("question_bank", {"course_version_id": course["_id"]}):
        for q in json.loads((DATA / "sample_bank.json").read_text(encoding="utf-8")):
            await store.put("question_bank", q)
    if not await store.get("question_papers", DEFAULT_PAPER_ID):
        await store.put("question_papers", empty_paper(DEFAULT_PAPER_ID, course))


def empty_paper(paper_id: str, course: dict[str, Any]) -> dict[str, Any]:
    """Same starting point as the frontend mock: A 5x2 compulsory, B 4x10 any 2."""
    questions = {f"Q{i}": blank(2) for i in range(1, 6)}
    questions.update({f"Q{i}": blank(10) for i in range(6, 10)})
    return {
        "_id": paper_id,
        "course_version_id": course["_id"],
        "status": "draft",
        "total_marks": 30,
        "cos_tested": [{"co_id": o["co_id"], "min_marks": 2} for o in course["outcomes"]],
        "sections": [
            {"name": "A", "attempt": 5, "children": [f"Q{i}" for i in range(1, 6)]},
            {"name": "B", "attempt": 2, "children": [f"Q{i}" for i in range(6, 10)]},
        ],
        "questions": questions,
        "accepted_flags": [],
    }


def blank(marks: int) -> dict[str, Any]:
    return {"text": None, "marks": marks, "co_id": None, "blooms_level": None,
            "tags_confirmed": False, "source": None, "card": None,
            "image_data_url": None, "solver_summary": None}


async def get_approved_course(course_version_id: str) -> dict[str, Any]:
    course = await get_store().get("course_versions", course_version_id)
    if not course:
        raise HTTPException(404, f"Course {course_version_id} not found.")
    if course.get("status") != "approved":
        raise HTTPException(409, "The COs for this course are not approved yet.")
    return course


async def get_paper(paper_id: str) -> dict[str, Any]:
    paper = await get_store().get("question_papers", paper_id)
    if not paper:
        raise HTTPException(404, f"Paper {paper_id} not found.")
    return paper


async def save_paper(paper: dict[str, Any]) -> None:
    await get_store().put("question_papers", paper)


async def bank_for_co(course_version_id: str, co_id: str) -> list[dict[str, Any]]:
    return await get_store().find(
        "question_bank", {"course_version_id": course_version_id, "co_id": co_id})
