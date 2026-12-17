"""Unit and contract integration tests for EE01 Personalized Learning."""

import json
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import database as core_database
from app.core.database import Base, get_db
from app.core.event_bus import event_bus
from app.main import create_app, register_event_handlers
from app.modules.ee01_learning.mastery_engine import update_concept_mastery
from app.modules.ee01_learning.quiz_bank import CS301_QUESTION_BANK
from app.modules.ee01_learning.seed_cs301 import COURSE_ID, seed_golden_ee01
from app.shared.contracts import AssessmentProcessedEvent, InterventionAssignedEvent

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"


def _build_test_client():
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
    event_bus.clear_subscribers()
    register_event_handlers()

    db = TestingSession()
    seed_golden_ee01(db)
    db.close()

    app = create_app()

    def override_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_db
    return TestClient(app), TestingSession


def _student_headers(student_id: str = "stu-aarav"):
    return {"X-Demo-User-Id": student_id, "X-Demo-Role": "STUDENT", "X-Demo-Name": "Aarav"}


def _faculty_headers():
    return {"X-Demo-User-Id": "user-faculty", "X-Demo-Role": "FACULTY", "X-Demo-Name": "Prof. Deshmukh"}


def test_student_dashboard_and_root_gap_diagnosis():
    client, _ = _build_test_client()
    resp = client.get(f"/api/v1/learning/students/me/dashboard?course_id={COURSE_ID}", headers=_student_headers())
    assert resp.status_code == 200
    data = resp.json()
    assert data["student_id"] == "stu-aarav"
    assert len(data["mastery_items"]) == 14
    assert len(data["learning_paths"]) >= 1
    path = data["learning_paths"][0]
    assert path["diagnosed_root_concept_name"] == "Pointers & References"
    assert "Pointers & References" in path["explanation"]


def test_rbac_student_isolation_and_graph_protection():
    client, _ = _build_test_client()
    # Student cannot read another student's mastery
    r1 = client.get("/api/v1/learning/students/stu-priya/mastery", headers=_student_headers("stu-aarav"))
    assert r1.status_code == 403

    # Student cannot edit course graph
    graph = client.get(f"/api/v1/learning/courses/{COURSE_ID}/graph", headers=_student_headers()).json()
    r2 = client.put(
        f"/api/v1/learning/courses/{COURSE_ID}/graph",
        json={"nodes": graph["nodes"], "edges": graph["edges"], "co_links": graph["co_links"]},
        headers=_student_headers(),
    )
    assert r2.status_code == 403


def test_dag_cycle_rejected():
    client, _ = _build_test_client()
    graph = client.get(f"/api/v1/learning/courses/{COURSE_ID}/graph", headers=_faculty_headers()).json()
    # Add invalid cycle: Stacks -> Arrays (Arrays is already ancestor of Stacks)
    cyclic_edges = graph["edges"] + [
        {"id": "bad-cycle", "prerequisite_concept_id": "c-stacks", "dependent_concept_id": "c-arrays", "strength": 1}
    ]
    r = client.put(
        f"/api/v1/learning/courses/{COURSE_ID}/graph",
        json={"nodes": graph["nodes"], "edges": cyclic_edges, "co_links": graph["co_links"]},
        headers=_faculty_headers(),
    )
    assert r.status_code == 400
    assert r.json()["detail"]["error"]["code"] == "CYCLE_DETECTED"


def test_full_closed_loop_reassessment_emits_event():
    client, _ = _build_test_client()
    dash = client.get(f"/api/v1/learning/students/me/dashboard?course_id={COURSE_ID}", headers=_student_headers()).json()
    path = dash["learning_paths"][0]
    path_id = path["id"]

    # Walk all 4 steps: DIAGNOSTIC -> CONCEPT_REVIEW -> ADAPTIVE_PRACTICE -> REASSESSMENT
    last_submit = None
    for step in path["steps"]:
        start = client.post(
            f"/api/v1/learning/paths/{path_id}/steps/{step['id']}/quiz/start",
            headers=_student_headers(),
        )
        assert start.status_code == 200
        q_payload = start.json()

        # Answer using correct index from CS301_QUESTION_BANK where available
        answers = []
        for q in q_payload["questions"]:
            slug = next(
                (s for s, items in CS301_QUESTION_BANK.items() if any(it["prompt"] == q["prompt"] for it in items)),
                None,
            )
            correct_idx = 0
            if slug:
                match = next(it for it in CS301_QUESTION_BANK[slug] if it["prompt"] == q["prompt"])
                correct_idx = match["correct_index"]
            answers.append({"question_id": q["question_id"], "selected_index": correct_idx})

        submit = client.post(
            f"/api/v1/learning/quizzes/{q_payload['attempt_id']}/submit",
            json={"answers": answers},
            headers=_student_headers(),
        )
        assert submit.status_code == 200
        last_submit = submit.json()

    assert last_submit is not None
    assert last_submit["attempt_mode"] == "REASSESSMENT"
    assert last_submit["score_pct"] == 100.0
    assert last_submit["improvement_delta_pct"] == 67.5
    assert last_submit["path_status"] == "COMPLETED"

    reassessment_events = [e for e in event_bus.published_log if e.get("event_type") == "ReassessmentCompleted"]
    assert len(reassessment_events) == 1
    assert reassessment_events[0]["intervention_id"] == "int-demo-aarav-co3"


def test_contract_events_and_persistent_difficulty_escalation():
    _, TestingSession = _build_test_client()
    ap_raw = json.loads((FIXTURES_DIR / "assessment_processed.json").read_text(encoding="utf-8"))
    ia_raw = json.loads((FIXTURES_DIR / "intervention_assigned.json").read_text(encoding="utf-8"))

    event_bus.publish(AssessmentProcessedEvent.model_validate(ap_raw))
    event_bus.publish(InterventionAssignedEvent.model_validate(ia_raw))

    db = TestingSession()
    try:
        for _ in range(3):
            row = update_concept_mastery(db, "stu-priya", "c-pointers", is_correct=False, difficulty="MEDIUM", course_id=COURSE_ID)
        assert row.persistent_difficulty is True
    finally:
        db.close()

    escalated = [e for e in event_bus.published_log if e.get("event_type") == "PersistentDifficultyEscalated"]
    assert len(escalated) >= 1
    assert escalated[-1]["student_id"] == "stu-priya"
