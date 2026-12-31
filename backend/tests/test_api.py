"""The full demo loop through the real endpoints, with Ollama faked."""

import io
import json

import pytest
from docx import Document
from fastapi.testclient import TestClient

from app.db.mongo import MemoryStore, set_store
from app.services import generator, llm

PASTE = """Instructions: Attempt all questions.
Q1. Define a process and list the states in its life cycle. [2]
Q2. Differentiate between a process and a thread. [2]
Q3. Define turnaround time and waiting time for a process. [2]
Q4. What is preemptive scheduling? Give one example. [2]
Q5. List any two page replacement policies with one line each. [2]
Q6. Explain the structure of an operating system with a neat diagram, and compare
monolithic and microkernel designs. [10]
Q7. For the given process table, compute average waiting time under FCFS and SJF, and state which performs better. (10 Marks)
Q8. Analyze the dining philosophers problem and design a semaphore-based solution that avoids deadlock. [10]
"""

TAGS = {"Q1": "CO1", "Q2": "CO1", "Q3": "CO2", "Q4": "CO2", "Q5": "CO4", "Q6": "CO1", "Q7": "CO2", "Q8": "CO3"}


@pytest.fixture
def client(monkeypatch):
    set_store(MemoryStore())
    calls = {"n": 0}

    async def fake_ollama(model, messages, *, json_schema=None, temperature=0.7, max_tokens=400):
        calls["n"] += 1
        if json_schema is not None:  # card
            return json.dumps({"reason": "It asks the student to apply the CO's method.",
                               "marking_scheme": [{"point": "Method", "marks": 4},
                                                  {"point": "Answer", "marks": 4}],
                               "model_answer": "Draw the chart and compare."})
        fresh = ["Compare SSTF and SCAN for the given request queue and justify the better one.",
                 "Explain indexed file allocation with a neat diagram and one advantage.",
                 "For the head position 53, compute total head movement under C-SCAN.",
                 "Describe how a directory tree supports file sharing between users.",
                 "Evaluate linked allocation for a log file that only grows at the end."]
        return fresh[calls["n"] % len(fresh)]

    monkeypatch.setattr(generator, "ollama_chat", fake_ollama)
    monkeypatch.setattr(generator, "gemini_available", lambda: False)
    from app.main import app

    with TestClient(app) as c:
        yield c


def test_full_loop(client):
    base = "/api/v1/papers/paper_001"
    assert client.get(base + "/course").json()["course_code"] == "CS301"

    # step 2: read pasted text, suggestions land in the right slots
    sugg = client.post(base + "/upload", data={"text": PASTE}).json()
    assert [s["id"] for s in sugg] == [f"Q{i}" for i in range(1, 9)]
    assert sugg[6]["marks"] == 10 and "Marks" not in sugg[6]["text"]
    assert "monolithic and microkernel" in sugg[5]["text"]  # wrapped line joined

    # nothing counts before confirming
    cov = {r["co_id"]: r for r in client.get(base + "/coverage").json()["cos"]}
    assert cov["CO1"]["flags"][0]["flag"] == "missing"

    tags = [{"id": s["id"], "text": s["text"], "marks": s["marks"], "co_id": TAGS[s["id"]],
             "blooms_level": s["suggested_blooms"]} for s in sugg]
    assert client.put(base + "/tags", json={"tags": tags}).status_code == 200

    # step 3: the section 5 flag
    cov = {r["co_id"]: r for r in client.get(base + "/coverage").json()["cos"]}
    assert cov["CO3"]["flags"][0] == {"flag": "skippable", "example_questions": ["Q6", "Q7"]}
    assert cov["CO5"]["flags"] == [{"flag": "missing", "example_questions": None}]

    # step 5: options first, cards after
    opts = client.post("/api/v1/factory/options",
                       json={"paper_id": "paper_001", "co_id": "CO5", "marks": 10, "rejected": []}).json()
    assert [o["source"] for o in opts] == ["new", "new", "new", "bank", "modified"]
    assert all(o["card"] is None for o in opts)
    card = client.get(f"/api/v1/factory/options/{opts[0]['option_id']}/card").json()
    assert sum(p["marks"] for p in card["marking_scheme"]) == 10  # scaled from 8 to the question's 10

    # step 7: add it to Q9, coverage updates
    paper = client.put(base + "/questions", json={"question_id": "Q9", "patch": {
        "text": opts[0]["text"], "co_id": "CO5", "blooms_level": 2, "source": "new", "card": card}}).json()
    assert paper["questions"]["Q9"]["tags_confirmed"] is True
    cov = {r["co_id"]: r for r in client.get(base + "/coverage").json()["cos"]}
    assert [f["flag"] for f in cov["CO5"]["flags"]] == ["skippable", "single_question"]

    # accept a leftover flag, approve, export
    r = client.put(base + "/accepted-flags", json={"co_id": "CO4", "flag": "too_light", "reason": "Lab exam"})
    assert r.json()["accepted_flags"][0]["reason"] == "Lab exam"
    assert client.post(base + "/approve").json()["status"] == "final"

    exported = json.loads(client.get(base + "/export?format=json").json())
    assert len(exported["questions"]) == 9 and exported["questions"][8]["co_id"] == "CO5"
    docx = client.get(base + "/export?format=docx")
    assert docx.status_code == 200
    text = "\n".join(c.text for t in Document(io.BytesIO(docx.content)).tables for row in t.rows for c in row.cells)
    assert "CO5" in text and "accepted: Lab exam" in text


def test_setup_checks(client):
    base = "/api/v1/papers/paper_001/setup"
    good = {"total_marks": 30, "cos_tested": [{"co_id": "CO1", "min_marks": 2}],
            "sections": [{"name": "A", "attempt": 5, "question_count": 5, "marks_per_question": 2},
                         {"name": "B", "attempt": 2, "question_count": 4, "marks_per_question": 10}]}
    assert client.put(base, json=good).status_code == 200
    bad = dict(good, total_marks=40)
    r = client.put(base, json=bad)
    assert r.status_code == 422 and "add up to 30" in r.json()["detail"]
    bad = dict(good, cos_tested=[{"co_id": "CO1", "min_marks": 31}])
    assert "cannot fit" in client.put(base, json=bad).json()["detail"]
    bad = dict(good, cos_tested=[{"co_id": "CO9", "min_marks": 1}])
    assert "not in the approved course" in client.put(base, json=bad).json()["detail"]


def test_no_model_gives_clear_error(client, monkeypatch):
    async def down(*a, **k):
        raise llm.LLMError("connection refused")

    monkeypatch.setattr(generator, "ollama_chat", down)
    r = client.post("/api/v1/factory/options", json={"paper_id": "paper_001", "co_id": "CO1", "marks": 2})
    assert r.status_code == 503 and "Start Ollama" in r.json()["detail"]


def test_one_line_paste(client):
    one_line = " ".join(PASTE.splitlines()[1:])
    got = client.post("/api/v1/papers/paper_001/upload", data={"text": one_line}).json()
    assert [s["id"] for s in got] == [f"Q{i}" for i in range(1, 9)]
    assert got[0]["text"] == "Define a process and list the states in its life cycle."


def test_docx_upload(client):
    doc = Document()
    t = doc.add_table(rows=3, cols=4)
    for row, vals in zip(t.rows, [("Q.No", "Question", "Marks", "CO"),
                                  ("Q1", "Define a process and list its states.", "2", "CO1"),
                                  ("Q6", "Explain the structure of an operating system with a diagram.", "10", "CO1")]):
        for c, v in zip(row.cells, vals):
            c.text = v
    buf = io.BytesIO()
    doc.save(buf)
    r = client.post("/api/v1/papers/paper_001/upload",
                    files={"file": ("paper.docx", buf.getvalue(),
                                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
    got = r.json()
    assert [(s["id"], s["marks"]) for s in got] == [("Q1", 2), ("Q6", 10)]
    assert got[0]["suggested_cos"][0] == "CO1"


def test_bad_rewrite_only_drops_that_option(client, monkeypatch):
    """A rewrite that fails its checks must not throw away the new questions."""
    fresh = iter([
        "Compare SSTF and SCAN for the given request queue and justify the better one.",
        "Explain indexed file allocation with a neat diagram and one advantage.",
        "For the head position 53, compute total head movement under C-SCAN.",
    ])

    async def fake(model, messages, *, json_schema=None, temperature=0.7, max_tokens=400, **kw):
        if "You rewrite" in messages[-1]["content"]:
            return "Too short"  # fails the checks every time
        return next(fresh)

    monkeypatch.setattr(generator, "ollama_chat", fake)
    r = client.post("/api/v1/factory/options", json={"paper_id": "paper_001", "co_id": "CO5", "marks": 10})
    assert r.status_code == 200, r.text
    assert [o["source"] for o in r.json()] == ["new", "new", "new", "bank"]


def test_start_empty_draft_clears_questions(client):
    base = "/api/v1/papers/paper_001"
    sugg = client.post(base + "/upload", data={"text": PASTE}).json()
    tags = [{"id": x["id"], "text": x["text"], "marks": x["marks"], "co_id": TAGS[x["id"]],
             "blooms_level": x["suggested_blooms"]} for x in sugg]
    client.put(base + "/tags", json={"tags": tags})
    client.put(base + "/accepted-flags", json={"co_id": "CO4", "flag": "too_light", "reason": "Lab"})
    before = client.get(base).json()
    paper = client.post(base + "/clear").json()
    assert all(q["text"] is None and not q["tags_confirmed"] for q in paper["questions"].values())
    assert paper["accepted_flags"] == [] and paper["status"] == "draft"
    assert paper["sections"] == before["sections"]  # the pattern stays
    assert {k: q["marks"] for k, q in paper["questions"].items()} == \
           {k: q["marks"] for k, q in before["questions"].items()}


def test_level_is_independent_of_co(client, monkeypatch):
    """CO3 is L4 in the course, but the teacher can ask for any level."""
    seen = []
    texts = iter([
        "Explain the critical section problem with an example.",
        "Describe the role of a semaphore in process synchronization.",
        "Explain how monitors differ from semaphores with one example.",
        "Design a deadlock-free solution for the readers-writers problem using semaphores.",
        "Develop a monitor-based solution for the bounded buffer problem.",
        "Propose a resource ordering scheme that prevents deadlock and justify it.",
        "Rewrite one", "Rewrite two", "Rewrite three", "Rewrite four",
    ])

    async def fake(model, messages, *, json_schema=None, temperature=0.7, max_tokens=400, **kw):
        seen.append(messages[-1]["content"])
        return next(texts)

    monkeypatch.setattr(generator, "ollama_chat", fake)
    url = "/api/v1/factory/options"
    low = client.post(url, json={"paper_id": "paper_001", "co_id": "CO3", "marks": 10, "blooms_level": 2})
    assert low.status_code == 200, low.text
    assert {o["blooms_level"] for o in low.json()} == {2}
    assert "Bloom's level: Understand" in seen[0]

    high = client.post(url, json={"paper_id": "paper_001", "co_id": "CO3", "marks": 10, "blooms_level": 6})
    assert high.status_code == 200, high.text
    assert {o["blooms_level"] for o in high.json()} == {6}
    assert any("Bloom's level: Create" in p for p in seen[3:])

    # levels outside L1-L6 are refused
    assert client.post(url, json={"paper_id": "paper_001", "co_id": "CO3", "marks": 10,
                                  "blooms_level": 9}).status_code == 422


def test_one_tap_flag_reasons(client):
    url = "/api/v1/papers/paper_001/accepted-flags"
    # a preset fills in its own text
    r = client.put(url, json={"co_id": "CO4", "flag": "too_light", "reason": "", "reason_code": "assessed_lab"})
    assert r.status_code == 200, r.text
    got = r.json()["accepted_flags"][0]
    assert got["reason_code"] == "assessed_lab" and got["reason"] == "Tested in the lab or practical exam"
    # a preset not offered for that flag is refused
    r = client.put(url, json={"co_id": "CO4", "flag": "too_light", "reason": "x", "reason_code": "core_co"})
    assert r.status_code == 422
    # "other" needs typed text
    r = client.put(url, json={"co_id": "CO3", "flag": "skippable", "reason": " ", "reason_code": "other"})
    assert r.status_code == 422
    r = client.put(url, json={"co_id": "CO3", "flag": "skippable", "reason": "Mini project", "reason_code": "other"})
    assert r.status_code == 200
    # old clients without a code still work
    r = client.put(url, json={"co_id": "CO5", "flag": "missing", "reason": "Lab exam"})
    assert r.status_code == 200 and r.json()["accepted_flags"][-1]["reason_code"] is None


def test_question_assistant(client, monkeypatch):
    seen = []

    async def fake(model, messages, *, json_schema=None, temperature=0.7, max_tokens=400, **kw):
        seen.append(messages)
        return "Question: Compare FCFS and SJF for the given processes. [10]"

    monkeypatch.setattr(generator, "ollama_chat", fake)
    url = "/api/v1/factory/assist"
    long_q = ("For the given process table with arrival and burst times, compute the average waiting "
              "time and turnaround time under FCFS and SJF and state which algorithm performs better and why.")
    r = client.post(url, json={"paper_id": "paper_001", "text": long_q, "instruction": "make it concise",
                               "co_id": "CO2", "marks": 10, "blooms_level": 4})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["text"] == "Compare FCFS and SJF for the given processes."  # prefix and marks cleaned off
    assert body["written_by"] == "qwen" and body["warnings"] == []
    prompt = seen[-1][-1]["content"]
    assert "Teacher's instruction: make it concise" in prompt and "CO: CO2" in prompt

    # a follow-up carries the earlier turn as chat history
    r = client.post(url, json={"paper_id": "paper_001", "text": body["text"], "instruction": "add numbers",
                               "history": [{"instruction": "make it concise", "text": body["text"]}]})
    assert r.status_code == 200
    roles = [m["role"] for m in seen[-1]]
    assert roles == ["system", "user", "assistant", "user"]

    # unknown CO is refused
    assert client.post(url, json={"paper_id": "paper_001", "text": long_q, "instruction": "x y",
                                  "co_id": "CO9"}).status_code == 422


def test_question_assistant_when_model_is_down(client, monkeypatch):
    async def down(*a, **k):
        raise llm.LLMError("Ollama not reachable or too slow")

    monkeypatch.setattr(generator, "ollama_chat", down)
    r = client.post("/api/v1/factory/assist", json={"paper_id": "paper_001",
                    "text": "Define a process.", "instruction": "make it harder"})
    assert r.status_code == 503 and "assistant could not answer" in r.json()["detail"]
