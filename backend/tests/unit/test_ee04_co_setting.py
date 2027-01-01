"""Unit and API tests for Feature 1.1 (CO Setting) diagnostics, preview, refinement & commit."""

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import database as core_database
from app.core.database import Base, get_db
from app.main import create_app
from app.modules.ee01_learning.seed_cs301 import COURSE_ID, seed_golden_ee01
from app.modules.ee04_obe.seed_obe import seed_golden_obe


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


def _coord_headers():
    return {"X-Demo-User-Id": "user-coord", "X-Demo-Role": "FACULTY", "X-Demo-Name": "Dr. Kulkarni"}


def test_diagnose_flags_vague_and_packed_cos_and_flat_climb(tmp_path):
    client = _build_client(tmp_path)
    resp = client.post(
        f"/api/v1/obe/courses/{COURSE_ID}/co-setting/diagnose",
        json={
            "outcomes": [
                {"co_code": "CO1", "statement": "Understand arrays and implement stacks and evaluate trees."},
                {"co_code": "CO2", "statement": "Know linked list concepts."},
            ]
        },
        headers=_coord_headers(),
    )
    assert resp.status_code == 200
    data = resp.json()

    co1 = data["outcomes"][0]
    flag_codes = {f["code"] for f in co1["flags"]}
    assert "VAGUE_VERB" in flag_codes
    assert "PACKED_OUTCOMES" in flag_codes

    vague_span = next(h for h in co1["highlights"] if h["kind"] == "VAGUE_VERB")
    assert co1["statement"][vague_span["start"]:vague_span["end"]] == "Understand"
    assert vague_span["suggested_replacement"] == "Implement"

    assert data["bloom_progression"]["is_climbing"] is False
    assert data["bloom_progression"]["warning"] is not None


def test_generate_requires_at_least_one_optional_input(tmp_path):
    client = _build_client(tmp_path)
    r = client.post(
        f"/api/v1/obe/courses/{COURSE_ID}/co-setting/generate",
        json={"syllabus_text": "", "guiding_prompt": "", "older_co_attainment": {}, "current_co_draft": []},
        headers=_coord_headers(),
    )
    assert r.status_code == 400
    assert r.json()["detail"]["error"]["code"] == "AT_LEAST_ONE_OPTIONAL_INPUT_REQUIRED"


def test_full_1_1_generate_refine_and_early_terminate_flow(tmp_path):
    client = _build_client(tmp_path)

    # 1. Upload syllabus first -> routed to 1.1_CO_SETTING
    up = client.post(
        f"/api/v1/obe/courses/{COURSE_ID}/documents/upload",
        data={"doc_type": "SYLLABUS"},
        files={"file": ("cs301_syllabus.txt", b"Unit 1: Arrays\nUnit 2: Linked Lists\nUnit 3: Stacks & Queues\nUnit 4: Trees\nUnit 5: Graphs", "text/plain")},
        headers=_coord_headers(),
    )
    assert up.status_code == 200
    doc_id = up.json()["id"]

    # 2. Generate 1.1 options using syllabus_doc_id + older attainment + rough current draft
    gen = client.post(
        f"/api/v1/obe/courses/{COURSE_ID}/co-setting/generate",
        json={
            "syllabus_doc_id": doc_id,
            "older_co_attainment": {"CO3": 48.0},
            "guiding_prompt": "Make CO3 practical and ensure Bloom climb.",
            "current_co_draft": [
                {"co_code": "CO3", "statement": "Understand stacks and queues."}
            ],
        },
        headers=_coord_headers(),
    )
    assert gen.status_code == 200
    s_data = gen.json()
    session_id = s_data["session_id"]
    assert s_data["iteration"] == 1
    assert len(s_data["first_view_diagnostics"]) == 1
    assert len(s_data["draft_options"]) >= 2

    opt_a = s_data["draft_options"][0]
    # New pipeline surfaces single-outcome drafts, one candidate per option.
    assert len(opt_a["outcomes"]) == 1
    assert opt_a["outcomes"][0]["co_code"] == "CO3"
    co3_preview = opt_a["outcomes"][0]["prospective_preview"]
    assert "48.0%" in co3_preview["historical_difficulty_note"]
    assert len(co3_preview["predicted_po_shift"]) >= 1

    # 3. Recursive refinement upgrading CO3 to L4_ANALYZE
    ref = client.post(
        f"/api/v1/obe/co-setting/sessions/{session_id}/refine",
        json={
            "selected_option_id": opt_a["option_id"],
            "nl_prompt": "Focus on stack overflow diagnostics",
            "bloom_target": "L4_ANALYZE",
            "target_co_codes": ["CO3"],
            "locked_co_codes": ["CO1", "CO2"],
        },
        headers=_coord_headers(),
    )
    assert ref.status_code == 200
    ref_data = ref.json()
    assert ref_data["iteration"] == 2
    refined_opt = ref_data["draft_options"][0]
    co3_after = next(o for o in refined_opt["outcomes"] if o["co_code"] == "CO3")
    assert co3_after["bloom_target_level"] == "L4_ANALYZE"

    # 4. Terminate at current step & commit into available COs for 1.2
    term = client.post(
        f"/api/v1/obe/co-setting/sessions/{session_id}/terminate",
        json={"selected_option_id": refined_opt["option_id"], "final_status": "APPROVED"},
        headers=_coord_headers(),
    )
    assert term.status_code == 200
    committed = term.json()
    assert len(committed) == 1
    assert committed[0]["co_code"] == "CO3"

    # Verify committed CO3 persisted in obe_course_outcomes
    cos = client.get(f"/api/v1/obe/courses/{COURSE_ID}/cos", headers=_coord_headers()).json()
    co3_db = next(c for c in cos if c["co_code"] == "CO3")
    assert co3_db["bloom_target_level"] == "L4_ANALYZE"
    assert co3_db["status"] == "APPROVED"


def test_generate_returns_three_hidden_strategy_drafts_without_leaking_strategies(tmp_path):
    client = _build_client(tmp_path)
    gen = client.post(
        f"/api/v1/obe/courses/{COURSE_ID}/co-setting/generate",
        json={"guiding_prompt": "Create practical data structures outcomes."},
        headers=_coord_headers(),
    )
    assert gen.status_code == 200
    data = gen.json()
    assert len(data["draft_options"]) == 3
    for option in data["draft_options"]:
        assert len(option["outcomes"]) == 1
        assert option["outcomes"][0]["statement"].strip()
        assert "quality_score" in option["outcomes"][0]
    serialized = str(data).lower()
    for hidden in ("minimal_repair", "assessment-ready", "assessment_ready", "elevated", "strategy"):
        assert hidden not in serialized
