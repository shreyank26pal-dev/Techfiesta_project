"""Sub-parts and OR pairs: setup shape, coverage maths, Word export."""

import io

import pytest
from docx import Document
from fastapi.testclient import TestClient

from app.db.mongo import MemoryStore, set_store

BASE = "/api/v1/papers/paper_001"


@pytest.fixture
def client():
    set_store(MemoryStore())
    from app.main import app

    with TestClient(app) as c:
        yield c


def _setup(client, sections, total, cos=None):
    return client.put(
        BASE + "/setup",
        json={
            "total_marks": total,
            "cos_tested": cos or [{"co_id": "CO1", "min_marks": 3}, {"co_id": "CO2", "min_marks": 2}],
            "sections": sections,
        },
    )


def _tag(qid, text, marks, co, level=2):
    return {"id": qid, "text": text, "marks": marks, "co_id": co, "blooms_level": level}


def test_or_pair_structure_and_both_sides_skippable(client):
    r = _setup(client, [{"name": "A", "attempt": 1, "question_count": 2,
                         "parts": [3, 2], "or_pairs": True}], 5)
    assert r.status_code == 200, r.text
    paper = r.json()
    sec = paper["sections"][0]
    assert sec["attempt"] == 1
    pair = sec["children"][0]
    assert pair["label"] == "Q1 / Q2" and pair["attempt"] == 1
    q1, q2 = pair["children"]
    assert q1["children"] == ["Q1a", "Q1b"]
    assert q2["children"] == ["Q2a", "Q2b"]
    assert paper["questions"]["Q1a"]["marks"] == 3
    assert paper["questions"]["Q2b"]["marks"] == 2

    tags = [_tag("Q1a", "State the laws of X.", 3, "CO1"),
            _tag("Q1b", "Give one example of X.", 2, "CO1"),
            _tag("Q2a", "Explain the principle of Y.", 3, "CO2"),
            _tag("Q2b", "Classify the following Y.", 2, "CO2")]
    assert client.put(BASE + "/tags", json={"tags": tags}).status_code == 200

    cov = {row["co_id"]: row for row in client.get(BASE + "/coverage").json()["cos"]}
    f1 = cov["CO1"]["flags"][0]
    assert cov["CO1"]["lowest_marks"] == 0
    assert f1["flag"] == "skippable" and set(f1["example_questions"]) == {"Q2a", "Q2b"}
    assert cov["CO2"]["flags"][0]["flag"] == "skippable"


def test_sub_parts_are_answered_together(client):
    # Any 1 of 2 questions, each split 3+2. CO1 sits on all of Q1 and on Q2(a):
    # whichever question the student picks, CO1 gets at least 3 marks.
    r = _setup(client, [{"name": "A", "attempt": 1, "question_count": 2, "parts": [3, 2]}], 5,
               cos=[{"co_id": "CO1", "min_marks": 4}, {"co_id": "CO2", "min_marks": 1}])
    assert r.status_code == 200, r.text
    assert [c["label"] for c in r.json()["sections"][0]["children"]] == ["Q1", "Q2"]

    tags = [_tag("Q1a", "Define the term A.", 3, "CO1"),
            _tag("Q1b", "List two uses of A.", 2, "CO1"),
            _tag("Q2a", "Define the term B.", 3, "CO1"),
            _tag("Q2b", "List two uses of B.", 2, "CO2")]
    assert client.put(BASE + "/tags", json={"tags": tags}).status_code == 200

    cov = {row["co_id"]: row for row in client.get(BASE + "/coverage").json()["cos"]}
    assert cov["CO1"]["lowest_marks"] == 3  # picking Q2 still brings Q2a's 3 marks
    assert cov["CO1"]["flags"][0]["flag"] == "below_minimum"  # min was 4


def test_setup_refuses_bad_patterns(client):
    r = _setup(client, [{"name": "A", "attempt": 1, "question_count": 3,
                         "parts": [3, 2], "or_pairs": True}], 5)
    assert r.status_code == 422 and "even number" in r.json()["detail"]

    r = _setup(client, [{"name": "A", "attempt": 2, "question_count": 2, "parts": [3, 2]}], 5)
    assert r.status_code == 422 and "add up to 10" in r.json()["detail"]

    r = _setup(client, [{"name": "A", "attempt": 1, "question_count": 1}], 5)
    assert r.status_code == 422 and "marks per question" in r.json()["detail"]


def test_flat_sections_keep_old_shape(client):
    r = _setup(client, [{"name": "A", "attempt": 2, "question_count": 2,
                         "marks_per_question": 5}], 10)
    assert r.status_code == 200, r.text
    assert r.json()["sections"][0]["children"] == ["Q1", "Q2"]


def test_word_export_prints_or_and_sub_part_labels(client):
    _setup(client, [{"name": "A", "attempt": 1, "question_count": 2,
                     "parts": [3, 2], "or_pairs": True}], 5)
    tags = [_tag("Q1a", "State the laws of X.", 3, "CO1"),
            _tag("Q1b", "Give one example of X.", 2, "CO1"),
            _tag("Q2a", "Explain the principle of Y.", 3, "CO2"),
            _tag("Q2b", "Classify the following Y.", 2, "CO2")]
    client.put(BASE + "/tags", json={"tags": tags})

    r = client.get(BASE + "/export?format=docx")
    assert r.status_code == 200
    doc = Document(io.BytesIO(r.content))
    cells = [c.text for t in doc.tables for row in t.rows for c in row.cells]
    assert "Q1 (a)" in cells and "Q2 (b)" in cells and "OR" in cells
    texts = [p.text for p in doc.paragraphs]
    assert "Solve one question from each pair." in texts
