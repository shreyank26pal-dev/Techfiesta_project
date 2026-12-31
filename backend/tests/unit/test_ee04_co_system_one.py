"""Unit and API tests for System One CO analysis (ported from root analyze.py)."""

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import config as core_config
from app.core import database as core_database
from app.core.database import Base, get_db
from app.main import create_app
from app.modules.ee01_learning.seed_cs301 import COURSE_ID, seed_golden_ee01
from app.modules.ee04_obe.seed_obe import seed_golden_obe
from app.modules.ee04_obe.system_one_analyzer import (
    CRITERIA,
    DEFAULT_DECISION_MODEL,
    DEFAULT_DECISION_URL,
    annotate,
    build_spans,
    compute_co_score,
    pick_regions,
)


def _build_client():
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

    app = create_app()

    def override_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_db
    return TestClient(app)


def _headers():
    return {"X-Demo-User-Id": "user-coord", "X-Demo-Role": "FACULTY", "X-Demo-Name": "Dr. Kulkarni"}


def test_compute_co_score_flagged_errors_dominate():
    assert compute_co_score([0.0] * 7) == 100
    assert compute_co_score([1.0] * 7) == 0
    assert compute_co_score([0.5] * 7) == 50

    clean = compute_co_score([0.05] * 7)
    one_severe_flaw = compute_co_score([0.95, 0.05, 0.05, 0.05, 0.05, 0.05, 0.05])
    # One severe flaw must drop the score far below a naive linear average (~82).
    assert clean == 95
    assert one_severe_flaw < 70
    assert one_severe_flaw == 64

    two_severe_flaws = compute_co_score([0.95, 0.95, 0.05, 0.05, 0.05, 0.05, 0.05])
    assert two_severe_flaws < one_severe_flaw


def test_span_region_helpers():
    text = "Understand database schemas"
    spans = build_spans(text)
    assert any(sid == "w0" and word == "Understand" for sid, word, *_ in spans)
    assert any(sid == "w0_1" and word == "Understand database" for sid, word, *_ in spans)

    picked = pick_regions(
        {
            "non_observable_verb_region": {
                "probabilities": {"w0": 0.9, "w0_1": 0.7, "none": 0.05}
            }
        },
        ["non_observable_verb"],
        spans,
        0.5,
    )
    assert len(picked) == 1
    assert text[picked[0][0] : picked[0][1]] == "Understand"
    assert annotate(text, [(picked[0][0], picked[0][1])]) == "[[Understand]] database schemas"


def test_analyze_endpoint_calls_system_one_and_returns_scores(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "test-key")
    core_config.get_settings.cache_clear()

    recorded_calls: list[dict] = []

    async def fake_post(self, url, headers=None, json=None, **kwargs):
        recorded_calls.append({"url": url, "headers": headers, "json": json})
        questions = json["questions"]
        if "non_observable_verb" in questions:
            outcome = json["state"]["course_outcome"]
            if "Understand" in outcome:
                answers = {qid: {"noul": 0.05} for qid, *_ in CRITERIA}
                answers["non_observable_verb"] = {"noul": 0.95}
            else:
                answers = {qid: {"noul": 0.04} for qid, *_ in CRITERIA}
        else:
            # Follow-up region choice question for flagged CO only
            answers = {
                "non_observable_verb_region": {
                    "probabilities": {"w0": 0.88, "none": 0.02}
                }
            }
        request = httpx.Request("POST", url)
        return httpx.Response(200, json={"answers": answers}, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    client = _build_client()
    resp = client.post(
        f"/api/v1/obe/courses/{COURSE_ID}/co-setting/analyze",
        json={
            "outcomes": [
                {"co_code": "CO1", "statement": "Understand database schemas."},
                {"co_code": "CO2", "statement": "Design normalized relational schemas."},
            ]
        },
        headers=_headers(),
    )
    core_config.get_settings.cache_clear()

    assert resp.status_code == 200
    data = resp.json()
    assert data["course_id"] == COURSE_ID
    assert data["model"] == DEFAULT_DECISION_MODEL
    assert len(data["outcomes"]) == 2

    co1, co2 = data["outcomes"]
    assert co1["co_code"] == "CO1"
    assert co1["score"] == 64
    assert co1["flagged_criteria"] == ["non_observable_verb"]
    assert co1["flagged_regions"][0]["text"] == "Understand"
    assert co1["flagged_regions"][0]["criterion_score"] == 0.95
    assert co1["flagged_regions"][0]["severity"] == "error"
    assert co1["flagged_regions"][0]["reason"]
    assert co1["annotated_statement"] == "[[Understand]] database schemas."

    assert co2["co_code"] == "CO2"
    assert co2["score"] == 96
    assert co2["flagged_criteria"] == []
    assert co2["flagged_regions"] == []

    # 2 initial calls + 1 follow-up region call (only CO1 was flagged)
    assert len(recorded_calls) == 3
    for call in recorded_calls:
        assert call["url"] == DEFAULT_DECISION_URL
        assert call["headers"]["Authorization"] == "Bearer test-key"
        assert call["json"]["model"] == DEFAULT_DECISION_MODEL


def test_analyze_endpoint_missing_api_key(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "")
    # Also ensure Settings doesn't read the real .env during this test
    fake_settings = core_config.Settings(nvidia_api_key="", _env_file=None)
    monkeypatch.setattr("app.modules.ee04_obe.system_one_analyzer.get_settings", lambda: fake_settings)

    client = _build_client()
    resp = client.post(
        f"/api/v1/obe/courses/{COURSE_ID}/co-setting/analyze",
        json={"outcomes": [{"co_code": "CO1", "statement": "Understand arrays."}]},
        headers=_headers(),
    )
    assert resp.status_code == 503
    assert resp.json()["detail"]["error"]["code"] == "MISSING_NVIDIA_API_KEY"


def test_analyze_highlights_yellow_warning_and_red_error_regions(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "test-key")
    core_config.get_settings.cache_clear()

    async def fake_post(self, url, headers=None, json=None, **kwargs):
        questions = json["questions"]
        if "non_observable_verb" in questions:
            answers = {qid: {"noul": 0.05} for qid, *_ in CRITERIA}
            answers["non_observable_verb"] = {"noul": 0.8}  # red (> 0.5)
            answers["vague_quantifiers"] = {"noul": 0.35}  # yellow (0.2 < x <= 0.5)
        else:
            answers = {
                "non_observable_verb_region": {"probabilities": {"w0": 0.9, "none": 0.02}},
                "vague_quantifiers_region": {"probabilities": {"w1": 0.85, "none": 0.05}},
            }
        request = httpx.Request("POST", url)
        return httpx.Response(200, json={"answers": answers}, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    client = _build_client()
    resp = client.post(
        f"/api/v1/obe/courses/{COURSE_ID}/co-setting/analyze",
        json={"outcomes": [{"co_code": "CO1", "statement": "Understand various schemas."}]},
        headers=_headers(),
    )
    core_config.get_settings.cache_clear()

    assert resp.status_code == 200
    co1 = resp.json()["outcomes"][0]
    assert co1["flagged_criteria"] == ["non_observable_verb"]
    assert len(co1["flagged_regions"]) == 2
    by_text = {r["text"]: r for r in co1["flagged_regions"]}
    assert by_text["Understand"]["severity"] == "error"
    assert by_text["Understand"]["criterion_score"] == 0.8
    assert by_text["various"]["severity"] == "warning"
    assert by_text["various"]["criterion_score"] == 0.35
    assert by_text["various"]["reason"]


def test_analyze_persists_to_saved_cos_and_delete_endpoint(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "test-key")
    core_config.get_settings.cache_clear()

    async def fake_post(self, url, headers=None, json=None, **kwargs):
        questions = json["questions"]
        if "non_observable_verb" in questions:
            answers = {qid: {"noul": 0.05} for qid, *_ in CRITERIA}
            answers["non_observable_verb"] = {"noul": 0.9}
        else:
            answers = {
                "non_observable_verb_region": {"probabilities": {"w0": 0.85, "none": 0.05}},
            }
        request = httpx.Request("POST", url)
        return httpx.Response(200, json={"answers": answers}, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    client = _build_client()
    # Save CO1 first; leave CO2 un-analyzed.
    resp = client.post(
        f"/api/v1/obe/courses/{COURSE_ID}/co-setting/analyze",
        json={"outcomes": [{"co_code": "CO1", "statement": "Understand complexity."}]},
        headers=_headers(),
    )
    core_config.get_settings.cache_clear()
    assert resp.status_code == 200

    cos = client.get(f"/api/v1/obe/courses/{COURSE_ID}/cos", headers=_headers()).json()
    co1 = next(c for c in cos if c["co_code"] == "CO1")
    co2 = next(c for c in cos if c["co_code"] == "CO2")
    assert co1["quality_feedback"]["system_one"]["score"] == resp.json()["outcomes"][0]["score"]
    assert "system_one" not in (co2.get("quality_feedback") or {})

    # Editing CO1 wording clears stale System One analysis.
    patched = client.patch(
        f"/api/v1/obe/courses/{COURSE_ID}/cos/{co1['id']}",
        json={"statement": "Analyze asymptotic time complexity."},
        headers=_headers(),
    )
    assert patched.status_code == 200
    assert "system_one" not in (patched.json().get("quality_feedback") or {})

    # Delete CO1 succeeds and removes it from saved COs.
    deleted = client.delete(
        f"/api/v1/obe/courses/{COURSE_ID}/cos/{co1['id']}",
        headers=_headers(),
    )
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    cos_after = client.get(f"/api/v1/obe/courses/{COURSE_ID}/cos", headers=_headers()).json()
    assert all(c["id"] != co1["id"] for c in cos_after)


