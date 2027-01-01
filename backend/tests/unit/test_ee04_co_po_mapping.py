"""Unit and API tests for Feature 1.2 (CO-PO/PSO Mapping) and Feature 1.1 enhancements."""

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import config as core_config
from app.core import database as core_database
from app.core.database import Base, get_db
from app.main import create_app
from app.modules.ee01_learning.seed_cs301 import seed_golden_ee01
from app.modules.ee04_obe.seed_obe import seed_golden_obe
from app.modules.ee04_obe.system_one_analyzer import DEFAULT_DECISION_MODEL, DEFAULT_DECISION_URL


def _build_client(tmp_path):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
    core_database.SessionLocal = TestingSession
    core_database.engine = engine
    Base.metadata.create_all(bind=engine)

    db = TestingSession()
    seed_golden_ee01(db)
    seed_golden_obe(db)
    db.close()

    import app.modules.ee04_obe.router as ee04_router
    ee04_router.UPLOAD_ROOT = tmp_path / "uploads"

    app = create_app()

    def override_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_db
    return TestClient(app)


FACULTY_HEADERS = {"X-Demo-User-Id": "fac-101", "X-Demo-Role": "FACULTY"}
HOD_HEADERS = {"X-Demo-User-Id": "hod-201", "X-Demo-Role": "HOD"}


def test_list_guru_courses_and_validation_flags(tmp_path):
    client = _build_client(tmp_path)
    resp = client.get("/api/v1/obe/co-po-mapping/courses", headers=FACULTY_HEADERS)
    assert resp.status_code == 200
    courses = {c["course_id"]: c for c in resp.json()}

    assert {"cs301-2026", "cs302-2026", "cs303-2026", "cs301-2025"}.issubset(courses.keys())
    cs301 = courses["cs301-2026"]
    assert cs301["status"] == "Draft"
    assert len(cs301["cos"]) == 6
    assert len(cs301["pos"]) == 15
    assert cs301["validation"]["is_valid"] is False

    flagged_po_ids = {f["po_id"] for f in cs301["validation"]["flags"] if f["type"] == "PO_NO_CO"}
    assert flagged_po_ids == {"PO7", "PO11"}
    major_flags = [f for f in cs301["validation"]["flags"] if f["type"] == "UNEXPLAINED_MAJOR_DISAGREEMENT"]
    assert len(major_flags) == 1
    assert major_flags[0]["co_id"] == "CO1" and major_flags[0]["po_id"] == "PO3"

    # Blocking flags prevent Draft -> Submitted transition
    sub_blocked = client.post("/api/v1/obe/co-po-mapping/courses/cs301-2026/submit", headers=FACULTY_HEADERS)
    assert sub_blocked.status_code == 422
    assert sub_blocked.json()["detail"]["error"]["code"] == "MATRIX_VALIDATION_FAILED"


def test_disagreement_note_enforcement_submit_and_hod_workflow(tmp_path):
    client = _build_client(tmp_path)

    # Strict disagreement mode rejects override without notes
    missing_note = client.put(
        "/api/v1/obe/co-po-mapping/courses/cs301-2026/cells",
        json={
            "strict_disagreement_notes": True,
            "cells": [{"co_id": "CO1", "po_id": "PO7", "value": "1", "notes": ""}],
        },
        headers=FACULTY_HEADERS,
    )
    assert missing_note.status_code == 400
    assert missing_note.json()["detail"]["error"]["code"] == "DISAGREEMENT_NOTE_REQUIRED"

    # Table-first inline save succeeds immediately without notes, leaving UNEXPLAINED_MAJOR_DISAGREEMENT blocking submit
    inline_save = client.put(
        "/api/v1/obe/co-po-mapping/courses/cs301-2026/cells",
        json={
            "cells": [
                {"co_id": "CO1", "po_id": "PO7", "value": "1"},
                {"co_id": "CO4", "po_id": "PO11", "value": "1"},
            ]
        },
        headers=FACULTY_HEADERS,
    )
    assert inline_save.status_code == 200
    assert inline_save.json()["cells"]["CO1::PO7"]["source"] == "edited"

    # Partial notes-only blur update preserves cell value ("1") while resolving major disagreement flags
    fixed = client.put(
        "/api/v1/obe/co-po-mapping/courses/cs301-2026/cells",
        json={
            "cells": [
                {"co_id": "CO1", "po_id": "PO3", "notes": "Complexity proofs precede design patterns in CS301."},
                {"co_id": "CO1", "po_id": "PO7", "notes": "Low algorithmic energy complexity touches sustainability."},
                {"co_id": "CO4", "po_id": "PO11", "notes": "Team graph-routing mini-project tracks milestones."},
            ]
        },
        headers=FACULTY_HEADERS,
    )
    assert fixed.status_code == 200
    data = fixed.json()
    assert data["cells"]["CO1::PO3"]["value"] == "1"
    assert data["cells"]["CO1::PO7"]["value"] == "1"
    assert data["validation"]["is_valid"] is True

    # Coordinator submits Draft -> Submitted
    submitted = client.post("/api/v1/obe/co-po-mapping/courses/cs301-2026/submit", headers=FACULTY_HEADERS)
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "Submitted"

    # Faculty cannot approve or return (403)
    forbidden = client.post("/api/v1/obe/co-po-mapping/courses/cs301-2026/approve", headers=FACULTY_HEADERS)
    assert forbidden.status_code == 403

    # HoD returns with revision comment -> Draft
    returned = client.post(
        "/api/v1/obe/co-po-mapping/courses/cs301-2026/return",
        json={"comment": "Please double-check CO5 alignment to PSO2."},
        headers=HOD_HEADERS,
    )
    assert returned.status_code == 200
    assert returned.json()["status"] == "Draft"
    assert "PSO2" in returned.json()["hod_comment"]

    # Coordinator re-submits, HoD approves -> Locked
    assert client.post("/api/v1/obe/co-po-mapping/courses/cs301-2026/submit", headers=FACULTY_HEADERS).status_code == 200
    locked = client.post("/api/v1/obe/co-po-mapping/courses/cs301-2026/approve", headers=HOD_HEADERS)
    assert locked.status_code == 200
    assert locked.json()["status"] == "Locked"
    assert locked.json()["approved_at"] is not None

    # Locked matrix rejects edits with 409
    read_only = client.put(
        "/api/v1/obe/co-po-mapping/courses/cs301-2026/cells",
        json={"cells": [{"co_id": "CO1", "po_id": "PO1", "value": "3", "accept_ai": True}]},
        headers=FACULTY_HEADERS,
    )
    assert read_only.status_code == 409
    assert read_only.json()["detail"]["error"]["code"] == "MATRIX_READ_ONLY"


def test_ai_suggest_and_exports(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "app.modules.ee04_obe.co_po_nemotron_mapper.get_settings",
        lambda: core_config.Settings(nvidia_api_key="", _env_file=None),
    )
    monkeypatch.setenv("NVIDIA_API_KEY", "")
    client = _build_client(tmp_path)

    suggested = client.post(
        "/api/v1/obe/co-po-mapping/courses/cs301-2026/ai-suggest",
        json={"overwrite_manual": True, "context_notes": "Emphasize algorithm engineering labs."},
        headers=FACULTY_HEADERS,
    )
    assert suggested.status_code == 200
    payload = suggested.json()
    assert len(payload["cells"]) == 6 * 15
    assert payload["cells"]["CO1::PO1"]["rationale"] != ""

    xlsx_resp = client.get("/api/v1/obe/co-po-mapping/courses/cs301-2026/export?format=xlsx", headers=FACULTY_HEADERS)
    assert xlsx_resp.status_code == 200
    assert "spreadsheetml" in xlsx_resp.headers["content-type"]
    assert xlsx_resp.content[:2] == b"PK"

    md_resp = client.get("/api/v1/obe/co-po-mapping/courses/cs301-2026/export?format=md", headers=FACULTY_HEADERS)
    assert md_resp.status_code == 200
    assert "text/markdown" in md_resp.headers["content-type"]
    assert b"| CO1 |" in md_resp.content

    imported = client.post(
        "/api/v1/obe/co-po-mapping/courses/cs301-2026/import",
        json={
            "cos": [
                {"co_id": "CO1", "co_text": "Formulate asymptotic algorithm bounds.", "bloom_level": "Analyze"},
                {"co_id": "CO2", "co_text": "Design balanced tree and graph data structures.", "bloom_level": "Create"},
            ],
            "pos": [],
            "run_ai_suggest": True,
        },
        headers=FACULTY_HEADERS,
    )
    assert imported.status_code == 200
    imp_data = imported.json()
    assert len(imp_data["cos"]) == 2
    assert len(imp_data["cells"]) == 2 * 15
    assert imp_data["status"] == "Draft"


def test_ee04_co_setting_doc_ids_context_notes_and_single_co_patch(tmp_path):
    client = _build_client(tmp_path)

    # Upload a syllabus doc first
    up = client.post(
        "/api/v1/obe/courses/cs301-2026/documents/upload",
        files={"file": ("cs301_syllabus.txt", b"Unit 1: Asymptotic bounds\nUnit 2: AVL Trees and Graphs", "text/plain")},
        headers=FACULTY_HEADERS,
    )
    assert up.status_code == 200
    doc_id = up.json()["id"]

    # Generate using guru-ui multi doc_ids + context_notes arrays
    gen = client.post(
        "/api/v1/obe/courses/cs301-2026/co-setting/generate",
        json={
            "doc_ids": [doc_id],
            "context_notes": ["Focus CO4 on graph traversal performance"],
        },
        headers=FACULTY_HEADERS,
    )
    assert gen.status_code == 200
    assert len(gen.json()["draft_options"]) >= 2

    # Patch single CO inline (BagView / FactoryView)
    patch = client.patch(
        "/api/v1/obe/courses/cs301-2026/cos/CO1",
        json={"statement": "Analyze recursive recurrence relations and Big-O bounds for linear and tree algorithms."},
        headers=FACULTY_HEADERS,
    )
    assert patch.status_code == 200
    patched = patch.json()
    assert patched["co_code"] == "CO1"
    assert "recurrence relations" in patched["statement"]
    assert patched["bloom_target_level"] == "L4_ANALYZE"


def test_ai_suggest_uses_nemotron_decision_when_key_set(tmp_path, monkeypatch):
    fake_settings = core_config.Settings(nvidia_api_key="test-nvidia-key", _env_file=None)
    monkeypatch.setattr("app.modules.ee04_obe.co_po_nemotron_mapper.get_settings", lambda: fake_settings)

    recorded_calls: list[dict] = []

    def fake_post(url, headers=None, json=None, **kwargs):
        recorded_calls.append({"url": url, "headers": headers, "json": json})
        answers = {}
        for po_code in json["questions"]:
            if po_code == "PO1":
                answers[po_code] = {"choice": "3", "probabilities": {"0": 0.05, "1": 0.10, "2": 0.15, "3": 0.70}}
            elif po_code == "PO7":
                answers[po_code] = {"choice": "0", "probabilities": {"0": 0.85, "1": 0.10, "2": 0.03, "3": 0.02}}
            else:
                answers[po_code] = {"choice": "2", "probabilities": {"0": 0.05, "1": 0.15, "2": 0.65, "3": 0.15}}
        return httpx.Response(200, json={"answers": answers}, request=httpx.Request("POST", url))

    monkeypatch.setattr("app.modules.ee04_obe.co_po_nemotron_mapper.httpx.post", fake_post)

    client = _build_client(tmp_path)
    resp = client.post(
        "/api/v1/obe/co-po-mapping/courses/cs301-2026/ai-suggest",
        json={"overwrite_manual": True, "context_notes": "Emphasize algorithm labs."},
        headers=FACULTY_HEADERS,
    )
    assert resp.status_code == 200
    payload = resp.json()

    # 6 COs => 6 batched Nemotron calls (15 PO/PSO questions each)
    assert len(recorded_calls) == 6
    for call in recorded_calls:
        assert call["url"] == DEFAULT_DECISION_URL
        assert call["headers"]["Authorization"] == "Bearer test-nvidia-key"
        assert call["json"]["model"] == DEFAULT_DECISION_MODEL
        assert call["json"]["state"]["additional_context"] == "Emphasize algorithm labs."
        assert len(call["json"]["questions"]) == 15

    assert len(payload["cells"]) == 6 * 15
    assert payload["cells"]["CO1::PO1"]["value"] == "3"
    assert "Nemotron Decision" in payload["cells"]["CO1::PO1"]["rationale"]
    assert "70% confidence" in payload["cells"]["CO1::PO1"]["rationale"]
    assert payload["cells"]["CO1::PO7"]["value"] == "NA"
    assert payload["cells"]["CO1::PO2"]["value"] == "2"


def test_ai_suggest_nemotron_error_returns_502(tmp_path, monkeypatch):
    fake_settings = core_config.Settings(nvidia_api_key="test-nvidia-key", _env_file=None)
    monkeypatch.setattr("app.modules.ee04_obe.co_po_nemotron_mapper.get_settings", lambda: fake_settings)

    def fake_post(url, headers=None, json=None, **kwargs):
        req = httpx.Request("POST", url)
        return httpx.Response(500, text="upstream error", request=req)

    monkeypatch.setattr("app.modules.ee04_obe.co_po_nemotron_mapper.httpx.post", fake_post)

    client = _build_client(tmp_path)
    resp = client.post(
        "/api/v1/obe/co-po-mapping/courses/cs301-2026/ai-suggest",
        json={"overwrite_manual": True},
        headers=FACULTY_HEADERS,
    )
    assert resp.status_code == 502
    assert resp.json()["detail"]["error"]["code"] == "SYSTEM_ONE_ERROR"
