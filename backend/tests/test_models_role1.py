"""Unit tests for Role 1 (Models) in Feature 2: Paper Studio.

Covers:
- Hybrid / verb Bloom's classification (single-verb & multi-clause exam questions)
- CO semantic/lexical matching and close-CO gap suggestions
- Quality checks (prompt leaks, length bounds, duplicate filtering) & T1 past-paper repeat check
- T1 saved answers cache (`ai_cache`), `regenerate=True` bypass, and custom `teacher_prompt` routing
- Gemini fallback (`written_by == "gemini"`, scaled marking scheme) & T1 rupee usage meter
- T1 textbook question fixer (`POST /api/v1/factory/align`)
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.core.settings import settings
from app.db.mongo import MemoryStore, get_store, set_store
from app.ml.repeats import find_past_paper_repeat
from app.ml.tagger import suggest_blooms, suggest_cos
from app.services import generator, llm
from app.services.cache import ai_cache


OUTCOMES = [
    {
        "co_id": "CO1",
        "statement": "Explain operating system structures, system calls, and process states.",
        "blooms_level": 2,
        "topics": ["OS structure", "system calls", "process states", "PCB"],
    },
    {
        "co_id": "CO2",
        "statement": "Apply CPU scheduling algorithms to compute waiting and turnaround times.",
        "blooms_level": 3,
        "topics": ["FCFS", "SJF", "Round Robin", "turnaround time", "waiting time"],
    },
    {
        "co_id": "CO3",
        "statement": "Analyze deadlock conditions and design semaphore synchronization solutions.",
        "blooms_level": 4,
        "topics": ["deadlock", "Banker's algorithm", "semaphores", "dining philosophers"],
    },
]


def test_blooms_single_and_multi_clause():
    assert suggest_blooms("Define a process and list its states.", mode="verbs") == 1
    assert suggest_blooms("Explain the structure of a microkernel OS.", mode="verbs") == 2
    assert suggest_blooms("Compute average waiting time under Round Robin.", mode="verbs") == 3
    # Multi-clause engineering question: highest cognitive demand (Analyze = L4) wins
    assert (
        suggest_blooms(
            "Define generalized linked list and analyze the time complexity of insertion.",
            mode="hybrid",
        )
        == 4
    )
    assert (
        suggest_blooms(
            "Design a semaphore-based solution for the reader-writer problem.",
            mode="hybrid",
        )
        == 6
    )


def test_co_suggestions_top1_and_close_gap():
    top = suggest_cos(
        "Compute waiting time and turnaround time for SJF and Round Robin scheduling.",
        OUTCOMES,
    )
    assert top[0] == "CO2"
    # Wide close_gap returns top-2 COs so the teacher sees both candidates
    both = suggest_cos(
        "Compute waiting time and turnaround time for SJF and Round Robin scheduling.",
        OUTCOMES,
        close_gap=1.0,
    )
    assert len(both) == 2 and both[0] == "CO2"


def test_quality_checks_and_past_paper_repeat():
    assert generator.check_question("Too short?", [], check_training=False) == "too short"
    assert (
        generator.check_question(
            "Syllabus topics: FCFS, SJF. Explain CPU scheduling in detail.",
            [],
            check_training=False,
        )
        == "prompt leaked into the answer"
    )
    existing = ["Compare SSTF and SCAN disk scheduling algorithms with an example."]
    assert (
        generator.check_question(
            "Compare SSTF and SCAN disk scheduling algorithms with an example!",
            existing,
            check_training=False,
        )
        == "repeats an existing or rejected question"
    )
    past = [
        {
            "text": "Explain Banker's algorithm for deadlock avoidance with a suitable example.",
            "year": "2024-25",
            "kind": "past_paper",
        }
    ]
    warn = find_past_paper_repeat(
        "Explain Banker's algorithm for deadlock avoidance with a suitable example.",
        past,
        cutoff=0.85,
    )
    assert warn is not None and "2024-25" in warn


@pytest.fixture
def role1_client(monkeypatch):
    set_store(MemoryStore())
    ai_cache.meter = type(ai_cache.meter)()  # fresh usage counters per test
    state = {"calls": 0, "models_seen": []}

    async def fake_ollama(model, messages, *, json_schema=None, temperature=0.7, max_tokens=280):
        state["calls"] += 1
        state["models_seen"].append(model)
        if json_schema is not None:
            return json.dumps(
                {
                    "reason": "Directly tests file allocation and disk scheduling under CO5.",
                    "marking_scheme": [
                        {"point": "Disk movement calculation", "marks": 3},
                        {"point": "Comparison and justification", "marks": 3},
                    ],
                    "model_answer": "Compute total head movement for each queue and pick the minimum.",
                }
            )
        pool = [
            "Compare C-SCAN and LOOK disk scheduling for a 200-cylinder drive with queue 98, 183, 37.",
            "Explain indexed file allocation with block pointers and state one drawback.",
            "For initial head 50, calculate total seek distance under SSTF for requests 82, 170, 43.",
            "Differentiate contiguous and linked file allocation on external fragmentation and random access.",
            "Analyze how UNIX inode indirection supports both small and multi-gigabyte files.",
            "Evaluate SCAN versus C-SCAN fairness for heavy edge-track disk workloads.",
            "Illustrate free-space management using bitmaps and calculate bitmap size for a 1 TB disk.",
        ]
        return pool[state["calls"] % len(pool)]

    monkeypatch.setattr(generator, "ollama_chat", fake_ollama)
    monkeypatch.setattr(generator, "gemini_available", lambda: False)
    from app.main import app

    with TestClient(app) as c:
        yield c, state


def test_saved_cache_hit_and_regenerate_bypass(role1_client):
    client, state = role1_client
    payload = {"paper_id": "paper_001", "co_id": "CO5", "marks": 8, "rejected": []}

    r1 = client.post("/api/v1/factory/options", json=payload)
    assert r1.status_code == 200
    calls_after_first = state["calls"]
    assert calls_after_first >= 3

    # Identical request hits saved `ai_cache` with zero extra LLM calls
    r2 = client.post("/api/v1/factory/options", json=payload)
    assert r2.status_code == 200
    assert state["calls"] == calls_after_first
    assert [o["text"] for o in r2.json()] == [o["text"] for o in r1.json()]
    assert client.get("/api/v1/usage").json()["cache_hits"] == 1

    # Regenerate bypasses cache and invokes the model freshly
    r3 = client.post("/api/v1/factory/options", json={**payload, "regenerate": True})
    assert r3.status_code == 200
    assert state["calls"] > calls_after_first


def test_teacher_prompt_routes_to_card_model(role1_client, monkeypatch):
    import dataclasses

    client, state = role1_client
    monkeypatch.setattr(
        generator,
        "settings",
        dataclasses.replace(settings, question_model="obe-qwen35", card_model="qwen3.5:4b"),
    )

    r = client.post(
        "/api/v1/factory/options",
        json={
            "paper_id": "paper_001",
            "co_id": "CO5",
            "marks": 6,
            "teacher_prompt": "Use a numerical hospital log server disk queue.",
        },
    )
    assert r.status_code == 200
    # Custom teacher instruction must use normal `card_model`, not fine-tuned writer
    assert all(m == "qwen3.5:4b" for m in state["models_seen"])


def test_gemini_fallback_and_usage_meter(role1_client, monkeypatch):
    client, _ = role1_client

    async def ollama_down(*a, **k):
        raise llm.LLMError("Ollama connection refused")

    async def fake_gemini_json(prompt: str, schema: type, paper_id: str | None = None):
        ai_cache.meter.record_gemini_usage(220, 480, paper_id=paper_id)
        return generator.GeminiOptions(
            options=[
                generator.GeminiOption(
                    source="new",
                    text="Compare SSTF and LOOK scheduling for head at 60 and queue 25, 90, 135.",
                    reason="Tests disk scheduling comparison under CO5.",
                    marking_scheme=[
                        generator._Point(point="SSTF movement", marks=4),
                        generator._Point(point="LOOK movement & comparison", marks=4),
                    ],
                    model_answer="SSTF moves 110 cylinders; LOOK moves 185 cylinders.",
                ),
                generator.GeminiOption(
                    source="bank",
                    bank_question_id="bank_07",
                    text="Compare contiguous, linked and indexed file allocation on random access and growth.",
                    reason="Bank question aligned with CO5 file allocation.",
                    marking_scheme=[
                        generator._Point(point="Three methods", marks=3),
                        generator._Point(point="Comparison", marks=3),
                    ],
                    model_answer="Indexed supports direct random access without external fragmentation.",
                ),
            ]
        )

    monkeypatch.setattr(generator, "ollama_chat", ollama_down)
    monkeypatch.setattr(generator, "gemini_available", lambda: True)
    monkeypatch.setattr(generator, "gemini_json", fake_gemini_json)

    r = client.post(
        "/api/v1/factory/options",
        json={"paper_id": "paper_001", "co_id": "CO5", "marks": 10},
    )
    assert r.status_code == 200
    opts = r.json()
    assert all(o["written_by"] == "gemini" for o in opts)
    # Gemini returns pre-built cards scaled to requested marks (10)
    assert sum(p["marks"] for p in opts[0]["card"]["marking_scheme"]) == 10

    usage = client.get("/api/v1/usage").json()
    assert usage["gemini_calls"] == 1
    assert usage["fallback_triggers"] == 1
    assert usage["total_gemini_cost_inr"] > 0
    assert "paper_001" in usage["per_paper_inr"]


def test_textbook_question_aligner(role1_client):
    client, _ = role1_client
    r = client.post(
        "/api/v1/factory/align",
        json={
            "paper_id": "paper_001",
            "co_id": "CO5",
            "book_question": "Define a process and list its life-cycle states.",
            "marks": 8,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["target_co_id"] == "CO5"
    # Detects topic drift (CO1 process states vs CO5 storage/files) or Bloom's mismatch
    assert any("CO1" in issue or "Bloom's level" in issue for issue in body["issues"])
    assert len(body["options"]) >= 1


def test_past_paper_warning_wired_in_options(role1_client):
    client, _ = role1_client
    import asyncio

    # Add a past_paper item to question_bank that matches one of fake_ollama's outputs
    asyncio.run(
        get_store().put(
            "question_bank",
            {
                "_id": "past_2024_q9",
                "course_version_id": "cv_cs301_2026_v1",
                "co_id": "CO5",
                "kind": "past_paper",
                "year": "2024",
                "text": "Explain indexed file allocation with block pointers and state one drawback.",
                "blooms_level": 4,
                "marks": 8,
            },
        )
    )
    r = client.post(
        "/api/v1/factory/options",
        json={"paper_id": "paper_001", "co_id": "CO5", "marks": 8, "regenerate": True},
    )
    assert r.status_code == 200
    all_warnings = [w for o in r.json() for w in o["warnings"]]
    assert any("past paper (2024)" in w for w in all_warnings)
