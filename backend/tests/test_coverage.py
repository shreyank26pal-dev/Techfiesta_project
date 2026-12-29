"""The worked example in plan section 5 must match exactly."""

import json
from pathlib import Path

from app.engines.coverage import compute_coverage
from app.services.courses import empty_paper

COURSE = json.loads((Path(__file__).parents[1] / "app/data/sample_course.json").read_text())

TAGS = {  # slot: (co, bloom) — the sample upload, Q9 left empty
    "Q1": ("CO1", 1), "Q2": ("CO1", 2), "Q3": ("CO2", 1), "Q4": ("CO2", 2), "Q5": ("CO4", 1),
    "Q6": ("CO1", 2), "Q7": ("CO2", 3), "Q8": ("CO3", 4),
}


def example_paper():
    paper = empty_paper("paper_001", COURSE)
    for qid, (co, bl) in TAGS.items():
        paper["questions"][qid].update(text=f"question {qid}", co_id=co, blooms_level=bl,
                                       tags_confirmed=True, source="uploaded")
    return paper


def by_co(report):
    return {row["co_id"]: row for row in report["cos"]}


def flags(row):
    return [f["flag"] for f in row["flags"]]


def test_section5_table():
    report = compute_coverage(COURSE, example_paper())
    assert report["printed_marks"] == 50
    r = by_co(report)
    assert (r["CO1"]["question_ids"], r["CO1"]["marks"], r["CO1"]["lowest_marks"]) == (["Q1", "Q2", "Q6"], 14, 4)
    assert flags(r["CO1"]) == []
    assert (r["CO2"]["marks"], r["CO2"]["lowest_marks"], flags(r["CO2"])) == (14, 4, [])
    assert (r["CO3"]["marks"], r["CO3"]["lowest_marks"]) == (10, 0)
    assert flags(r["CO3"]) == ["skippable", "single_question"]
    assert r["CO3"]["flags"][0]["example_questions"] == ["Q6", "Q7"]  # "Picking Q6 and Q7 skips CO3"
    assert (r["CO4"]["marks"], r["CO4"]["lowest_marks"]) == (2, 2)
    assert flags(r["CO4"]) == ["too_light", "single_question"]
    assert flags(r["CO5"]) == ["missing"]
    assert abs(r["CO1"]["share"] - 0.28) < 1e-9


def test_section5_fix_steps():
    paper = example_paper()
    # 1. add a 10-mark CO5 question as Q9: Skippable and Single question
    paper["questions"]["Q9"].update(text="CO5 q", co_id="CO5", blooms_level=2, tags_confirmed=True)
    r = by_co(compute_coverage(COURSE, paper))
    assert r["CO5"]["marks"] == 10 and abs(r["CO5"]["share"] - 0.2) < 1e-9
    assert flags(r["CO5"]) == ["skippable", "single_question"]
    # 2. swap Q2 (CO1) for a 2-mark CO5 question: CO5 flags clear, CO1 still fine
    paper["questions"]["Q2"].update(text="CO5 short", co_id="CO5", blooms_level=1)
    r = by_co(compute_coverage(COURSE, paper))
    assert (r["CO5"]["marks"], r["CO5"]["lowest_marks"], flags(r["CO5"])) == (12, 2, [])
    assert flags(r["CO1"]) == [] and r["CO1"]["lowest_marks"] == 2


def test_unconfirmed_questions_do_not_count():
    paper = example_paper()
    paper["questions"]["Q8"]["tags_confirmed"] = False
    assert flags(by_co(compute_coverage(COURSE, paper))["CO3"]) == ["missing"]


def test_only_ticked_cos_are_checked():
    paper = example_paper()
    paper["cos_tested"] = [{"co_id": "CO1", "min_marks": 2}, {"co_id": "CO2", "min_marks": 2}]
    assert [row["co_id"] for row in compute_coverage(COURSE, paper)["cos"]] == ["CO1", "CO2"]


def test_below_minimum_and_blooms_too_low():
    paper = example_paper()
    paper["cos_tested"][3]["min_marks"] = 5  # CO4 gets 2 at most from compulsory Q5
    paper["questions"]["Q8"]["blooms_level"] = 1  # CO3 is L4 but only L1 marks
    r = by_co(compute_coverage(COURSE, paper))
    assert "below_minimum" in flags(r["CO4"])
    assert "blooms_too_low" in flags(r["CO3"])


def test_too_heavy_needs_three_cos():
    paper = example_paper()
    for q in ("Q6", "Q7", "Q8"):
        paper["questions"][q]["co_id"] = "CO1"
    r = by_co(compute_coverage(COURSE, paper))
    assert "too_heavy" in flags(r["CO1"])
    paper["cos_tested"] = paper["cos_tested"][:2]
    r = by_co(compute_coverage(COURSE, paper))
    assert "too_heavy" not in flags(r["CO1"])
