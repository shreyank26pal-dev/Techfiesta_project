"""The only place feature 2 reads COs and the question bank from.
Until feature 1 is connected, they come from data/*.json (plus any local
git-ignored training/data/pict_master_dataset.csv bank) on first use."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from app.db.mongo import get_store

DATA = Path(__file__).resolve().parents[1] / "data"
REPO_ROOT = Path(__file__).resolve().parents[3]
LOCAL_MASTER_CSV = REPO_ROOT / "training" / "data" / "pict_master_dataset.csv"
DEFAULT_PAPER_ID = "paper_001"


def _catalog_courses() -> list[dict[str, Any]]:
    """Collect sample_course.json + every approved course in pict_sy_courses.json."""
    courses: list[dict[str, Any]] = []
    sample = json.loads((DATA / "sample_course.json").read_text(encoding="utf-8"))
    courses.append(sample)

    catalog_path = DATA / "pict_sy_courses.json"
    if catalog_path.exists():
        raw = json.loads(catalog_path.read_text(encoding="utf-8"))
        if isinstance(raw.get("demo_sample_course"), dict):
            courses.append(raw["demo_sample_course"])
        for group_key in (
            "unseen_eval_courses_2026_27_sem4",
            "training_courses_2025_26",
            "additional_official_courses",
        ):
            for c in raw.get(group_key, []):
                if isinstance(c, dict) and c.get("_id"):
                    courses.append(c)
    return courses


async def seed() -> None:
    """Load all approved courses, public & local official question banks, and default paper_001."""
    store = get_store()
    all_courses = _catalog_courses()

    # Map course_code -> list of course_version_ids (including legacy_code_2025 aliases)
    code_to_cvids: dict[str, list[str]] = {}
    valid_cos_by_cvid: dict[str, set[str]] = {}
    for c in all_courses:
        cvid = c["_id"]
        await store.put("course_versions", c)
        valid_cos_by_cvid[cvid] = {o["co_id"] for o in c.get("outcomes", [])}
        code_to_cvids.setdefault(str(c["course_code"]), []).append(cvid)
        legacy = c.get("legacy_code_2025")
        if legacy:
            code_to_cvids.setdefault(str(legacy), []).append(cvid)

    # Seed public sample_bank.json + pict_sy_bank.json
    for bank_file in ("sample_bank.json", "pict_sy_bank.json"):
        bp = DATA / bank_file
        if bp.exists():
            for q in json.loads(bp.read_text(encoding="utf-8")):
                if not await store.get("question_bank", q["_id"]):
                    await store.put("question_bank", q)

    # Dynamically seed local official PICT paper questions (git-ignored training/data/)
    if LOCAL_MASTER_CSV.exists():
        with LOCAL_MASTER_CSV.open("r", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                cc = str(row.get("course_code", "")).strip()
                co_id = str(row.get("co_id", "")).strip()
                text = str(row.get("text", "")).strip()
                qid_base = str(row.get("id", "")).strip()
                if not (cc and co_id and text and qid_base):
                    continue
                try:
                    bl = max(1, min(6, int(row.get("blooms_level") or 3)))
                except ValueError:
                    bl = 3
                for cvid in code_to_cvids.get(cc, []):
                    if co_id not in valid_cos_by_cvid.get(cvid, set()):
                        continue
                    doc_id = f"pict_{cvid}_{qid_base}"
                    if not await store.get("question_bank", doc_id):
                        await store.put(
                            "question_bank",
                            {
                                "_id": doc_id,
                                "course_version_id": cvid,
                                "kind": "bank",
                                "text": text,
                                "co_id": co_id,
                                "blooms_level": bl,
                                "tags_confirmed": True,
                            },
                        )

    # Keep paper_001 seeded with sample_course.json by default so existing tests pass
    default_course = all_courses[0]
    if not await store.get("question_papers", DEFAULT_PAPER_ID):
        await store.put("question_papers", empty_paper(DEFAULT_PAPER_ID, default_course))


async def list_approved_courses() -> list[dict[str, Any]]:
    """All approved courses available for Paper Studio Setup."""
    courses = await get_store().find("course_versions", {"status": "approved"})
    # Put PICT official courses in clean code order, with CS301 sample at the end (or keep stable)
    def _sort_key(c: dict[str, Any]) -> tuple[int, str]:
        is_demo = 1 if c.get("course_code") == "CS301" else 0
        return (is_demo, str(c.get("course_title", "")))

    courses.sort(key=_sort_key)
    return courses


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


async def switch_paper_course(paper_id: str, course_version_id: str) -> dict[str, Any]:
    """Switch a paper to another approved course, resetting COs tested and draft question slots."""
    paper = await get_paper(paper_id)
    course = await get_approved_course(course_version_id)
    if paper["course_version_id"] == course["_id"]:
        return paper
    total_marks = paper.get("total_marks", 30)
    n_cos = max(1, len(course["outcomes"]))
    default_min = min(2, max(0, total_marks // n_cos))
    paper["course_version_id"] = course["_id"]
    paper["status"] = "draft"
    paper["cos_tested"] = [{"co_id": o["co_id"], "min_marks": default_min} for o in course["outcomes"]]
    paper["questions"] = {qid: blank(q["marks"]) for qid, q in paper["questions"].items()}
    paper["accepted_flags"] = []
    await save_paper(paper)
    return paper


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
