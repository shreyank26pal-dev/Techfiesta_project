"""Coverage report (plan step 3 and section 5). Python only, never an LLM.

Works on plain dicts so it is fast and easy to test; the routers pass
`model_dump(by_alias=True)` of the Paper and CourseVersion models.
"""

from __future__ import annotations

from typing import Any, Optional

from app.core.settings import FlagLimits, settings
from app.engines.everypath import lowest


def counts(q: Optional[dict[str, Any]]) -> bool:
    """A question counts only once it has text and its tags are confirmed."""
    return bool(q and q.get("text") is not None and q.get("tags_confirmed"))


def leaf_ids(children: list[Any]) -> list[str]:
    """All slot ids under these children, in paper order. A child is either
    a slot id (str) or a group dict with label/attempt/children."""
    out: list[str] = []
    for child in children:
        if isinstance(child, str):
            out.append(child)
        else:
            out.extend(leaf_ids(child["children"]))
    return out


def _node(child: Any, questions: dict[str, Any]) -> dict[str, Any]:
    if isinstance(child, str):
        q = questions.get(child)
        ok = counts(q)
        return {
            "id": child,
            "marks": q["marks"] if q else 0,
            "co_id": q.get("co_id") if ok else None,
        }
    kids = [_node(c, questions) for c in child["children"]]
    # attempt None = a question with sub-parts: all answered together.
    return {"attempt": min(child.get("attempt") or len(kids), len(kids)), "children": kids}


def paper_tree(paper: dict[str, Any]) -> dict[str, Any]:
    """Paper -> tree for the every-choice check. Unconfirmed = empty slot."""
    sections = []
    for section in paper["sections"]:
        kids = [_node(c, paper["questions"]) for c in section["children"]]
        sections.append({"attempt": min(section["attempt"], len(kids)), "children": kids})
    return {"attempt": len(sections), "children": sections}


def _choice_questions(paper: dict[str, Any]) -> set[str]:
    """Questions under any group where the student has a real choice."""
    out: set[str] = set()

    def walk(children: list[Any], attempt: int) -> None:
        choice = attempt < len(children)
        for child in children:
            if choice:
                out.update(leaf_ids([child]))
            if isinstance(child, dict):
                walk(child["children"], child.get("attempt") or len(child["children"]))

    for section in paper["sections"]:
        walk(section["children"], section["attempt"])
    return out


def compute_coverage(
    course: dict[str, Any],
    paper: dict[str, Any],
    limits: FlagLimits = settings.flags,
) -> dict[str, Any]:
    questions = paper["questions"]
    printed = sum(q["marks"] for q in questions.values())
    ticked = len(paper["cos_tested"])
    tree = paper_tree(paper)
    choice_qs = _choice_questions(paper)
    outcome_level = {o["co_id"]: o["blooms_level"] for o in course["outcomes"]}

    cos = []
    for tested in paper["cos_tested"]:
        co_id, min_marks = tested["co_id"], tested["min_marks"]
        qids = [qid for qid, q in questions.items() if counts(q) and q["co_id"] == co_id]
        marks = sum(questions[qid]["marks"] for qid in qids)
        share = marks / printed if printed else 0.0
        levels = sorted({questions[qid]["blooms_level"] for qid in qids
                         if questions[qid].get("blooms_level") is not None})
        row = {"co_id": co_id, "marks": marks, "share": share, "question_ids": qids,
               "blooms_levels": levels, "lowest_marks": 0, "flags": []}

        if marks == 0:  # if a CO is missing, show only that flag
            row["flags"] = [{"flag": "missing"}]
            cos.append(row)
            continue

        low, picked = lowest(tree, co_id)
        row["lowest_marks"] = low
        # Name only the choices that cause the low result, not compulsory ones.
        culprits = [qid for qid in picked if qid in choice_qs
                    and not (counts(questions.get(qid)) and questions[qid]["co_id"] == co_id)]
        if low == 0:
            row["flags"].append({"flag": "skippable", "example_questions": culprits})
        elif low < min_marks:
            row["flags"].append({"flag": "below_minimum", "example_questions": culprits})

        if share < limits.too_light_share:
            row["flags"].append({"flag": "too_light"})
        if share > limits.too_heavy_share and ticked >= limits.too_heavy_min_cos:
            row["flags"].append({"flag": "too_heavy"})

        if outcome_level.get(co_id, 0) >= limits.blooms_check_from_level:
            l1 = sum(questions[qid]["marks"] for qid in qids if questions[qid].get("blooms_level") == 1)
            if l1 / marks >= limits.blooms_low_share:
                row["flags"].append({"flag": "blooms_too_low"})
        if len(qids) == 1:
            row["flags"].append({"flag": "single_question"})
        cos.append(row)

    return {"printed_marks": printed, "cos": cos}
