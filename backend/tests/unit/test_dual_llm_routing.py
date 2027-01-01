"""Unit tests for simultaneous dual-model routing (Qwen for text vs Gemini for diagrams/images)."""

import io
import json
from types import SimpleNamespace

import fitz
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from pydantic import BaseModel
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import database as core_database
from app.core.database import Base, get_db
from app.main import create_app
from app.modules.ee01_learning.seed_cs301 import seed_golden_ee01
from app.modules.ee04_obe.seed_obe import seed_golden_obe
from app.shared import llm_client as llm_module


class _SampleOut(BaseModel):
    answer: str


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


def test_text_routes_to_qwen_and_diagram_routes_to_gemini(monkeypatch, tmp_path):
    client_obj = llm_module.LLMClient()
    client_obj.settings = SimpleNamespace(
        ollama_enabled=True,
        ollama_url="http://127.0.0.1:11434",
        qwen_model="qwen3.5:4b",
        gemini_enabled=True,
        gemini_api_key="test-key",
        gemini_model="gemini-2.5-flash",
        llm_timeout_s=5.0,
        demo_cache_mode=False,
    )

    calls = []

    def fake_post(url, json=None, timeout=None):
        calls.append((url, json))

        class _Resp:
            status_code = 200
            text = ""

            def raise_for_status(self):
                return None

            def json(self):
                if "/api/chat" in url:
                    return {
                        "message": {
                            "content": '<think>internal</think>{"answer": "qwen-text-ok"}'
                        }
                    }
                return {
                    "candidates": [
                        {"content": {"parts": [{"text": '{"answer": "gemini-diagram-ok"}'}]}}
                    ]
                }

        return _Resp()

    monkeypatch.setattr(llm_module.httpx, "post", fake_post)

    # 1. Text-only workload -> Ollama Qwen
    res_text, info_text = client_obj.generate_structured_with_meta(
        prompt="Make this CO concise",
        response_schema=_SampleOut,
        cache_key="test-text",
        has_images_or_diagrams=False,
    )
    assert res_text.answer == "qwen-text-ok"
    assert info_text.model_used == "qwen3.5:4b"
    assert info_text.modality == "text"
    assert "/api/chat" in calls[0][0]
    assert calls[0][1]["think"] is False

    # 2. Diagram/image workload -> Gemini multimodal with inline_data
    res_img, info_img = client_obj.generate_structured_with_meta(
        prompt="Extract syllabus outcomes from flowchart diagram",
        response_schema=_SampleOut,
        cache_key="test-diagram",
        has_images_or_diagrams=True,
        images_b64=[{"page": 1, "mime_type": "image/png", "data_b64": "QUJD"}],
    )
    assert res_img.answer == "gemini-diagram-ok"
    assert info_img.model_used == "gemini-2.5-flash"
    assert info_img.modality == "diagram_or_image"
    assert "generativelanguage.googleapis.com" in calls[1][0]
    assert calls[1][1]["contents"][0]["parts"][1]["inline_data"]["data"] == "QUJD"


def test_upload_detects_diagram_modality_and_offline_concise_refine(tmp_path):
    client = _build_client(tmp_path)

    # 1. Plain text syllabus -> recommended_llm = "qwen"
    txt_up = client.post(
        "/api/v1/obe/courses/cs301-2026/documents/upload",
        files={"file": ("syllabus_text.txt", b"Unit 1: Asymptotic complexity and recurrence trees.", "text/plain")},
        headers=FACULTY_HEADERS,
    )
    assert txt_up.status_code == 200
    assert txt_up.json()["has_images_or_diagrams"] is False
    assert txt_up.json()["recommended_llm"] == "qwen"

    # 2. Diagram PNG upload -> recommended_llm = "gemini"
    img = Image.new("RGB", (320, 120), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((20, 20), "CS301 Architecture Flowchart", fill="black")
    draw.rectangle((20, 50, 120, 90), outline="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")

    png_up = client.post(
        "/api/v1/obe/courses/cs301-2026/documents/upload",
        files={"file": ("syllabus_flowchart.png", buf.getvalue(), "image/png")},
        headers=FACULTY_HEADERS,
    )
    assert png_up.status_code == 200
    assert png_up.json()["has_images_or_diagrams"] is True
    assert png_up.json()["diagram_pages"] == [1]
    assert png_up.json()["recommended_llm"] == "gemini"

    # 3. CO generation from diagram doc reports diagram_or_image modality
    gen = client.post(
        "/api/v1/obe/courses/cs301-2026/co-setting/generate",
        json={"doc_ids": [png_up.json()["id"]]},
        headers=FACULTY_HEADERS,
    )
    assert gen.status_code == 200
    gen_data = gen.json()
    assert gen_data["model_routing"]["modality"] == "diagram_or_image"

    # 4. Offline "make this CO concise" works on the single generated outcome
    # and locked outcomes stay untouched.
    longest_option = max(
        gen_data["draft_options"],
        key=lambda opt: len(opt["outcomes"][0]["statement"].split()),
    )
    before_words = longest_option["outcomes"][0]["statement"].split()
    concise_refine = client.post(
        f"/api/v1/obe/co-setting/sessions/{gen_data['session_id']}/refine",
        json={
            "selected_option_id": longest_option["option_id"],
            "nl_prompt": "make this CO concise",
        },
        headers=FACULTY_HEADERS,
    )
    assert concise_refine.status_code == 200
    concise_data = concise_refine.json()
    assert concise_data["model_routing"]["modality"] == "text"
    concise_option = concise_data["draft_options"][0]
    after_outcome = concise_option["outcomes"][0]
    if len(before_words) > 9:
        assert len(after_outcome["statement"].split()) <= 8
    else:
        assert after_outcome["statement"] == longest_option["outcomes"][0]["statement"]

    locked_refine = client.post(
        f"/api/v1/obe/co-setting/sessions/{gen_data['session_id']}/refine",
        json={
            "selected_option_id": concise_option["option_id"],
            "nl_prompt": "make this CO concise",
            "locked_co_codes": [after_outcome["co_code"]],
        },
        headers=FACULTY_HEADERS,
    )
    assert locked_refine.status_code == 200
    locked_data = locked_refine.json()
    assert locked_data["draft_options"][0]["outcomes"][0]["statement"] == after_outcome["statement"]
