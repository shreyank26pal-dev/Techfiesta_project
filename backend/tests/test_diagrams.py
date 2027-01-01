"""Unit tests for Diagram Question Engine ('describe' & 'upload' modes + Word .docx embed)."""

from __future__ import annotations

import base64
import io
import json

import pytest
from docx import Document
from fastapi.testclient import TestClient
from PIL import Image

from app.db.mongo import MemoryStore, set_store
from app.services import diagrams
from app.services.diagrams import solve_and_verify_equations


def _sample_png_data_url() -> str:
    im = Image.new("RGB", (240, 140), color=(248, 250, 252))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def test_sympy_solver_verifies_solvable_and_rejects_contradiction():
    ok, solved, summary = solve_and_verify_equations(
        known_values={"L": 6.0, "F": 30.0, "a": 2.0},
        unknowns=["R_A", "R_B"],
        equations=["R_A + R_B - F", "R_B * L - F * a"],
    )
    assert ok is True
    assert solved["R_B"] == 10.0
    assert solved["R_A"] == 20.0
    assert "R_A = 20" in summary

    # Inconsistent / unsolvable equations rejected cleanly
    bad_ok, _, _ = solve_and_verify_equations(
        known_values={},
        unknowns=["x"],
        equations=["x - 5", "x - 9"],
    )
    assert bad_ok is False


@pytest.fixture
def diag_client(monkeypatch):
    set_store(MemoryStore())

    async def fake_ollama(model, messages, *, json_schema=None, temperature=0.35, max_tokens=900):
        prompt_text = messages[-1]["content"]
        if "faculty-uploaded diagram" in prompt_text:
            return json.dumps(
                {
                    "question_text": (
                        "For the complex stepped pulley mechanism shown in the figure, "
                        "given load W = 600 N, angle theta = 30 deg, and mu = 0.25, "
                        "determine the minimum pull P required for impending upward motion."
                    ),
                    "diagram_title": "Stepped Pulley Assembly",
                    "known_values": {"W": 600.0, "mu": 0.25},
                    "unknowns": ["N_force", "P_pull"],
                    "sympy_equations": [
                        "N_force - W * cos(pi/6)",
                        "P_pull - W * sin(pi/6) - mu * N_force",
                    ],
                    "reason": "Tests equilibrium analysis on a complex mechanical figure.",
                    "marking_scheme": [
                        {"point": "Free-body normal reaction", "marks": 4},
                        {"point": "Impending motion force P", "marks": 6},
                    ],
                    "model_answer_note": "Resolve forces parallel and perpendicular to the contact surface.",
                }
            )
        return json.dumps(
            {
                "diagram_type": "beam_2d",
                "diagram_title": "Simply Supported Beam AB",
                "question_text": (
                    "A simply supported beam AB of span 6 m carries a point load of 24 kN "
                    "at 2 m from hinge A and roller B at 6 m. Calculate support reactions R_Ay and R_B."
                ),
                "span_m": 6.0,
                "supports": [
                    {"label": "A", "x": 0.0, "kind": "hinge"},
                    {"label": "B", "x": 6.0, "kind": "roller"},
                ],
                "point_loads": [{"label": "P", "mag_kN": 24.0, "x": 2.0, "angle_deg": 90.0}],
                "udls": [],
                "known_values": {"L": 6.0, "P": 24.0, "a": 2.0},
                "unknowns": ["R_Ay", "R_B"],
                "sympy_equations": ["R_Ay + R_B - P", "R_B * L - P * a"],
                "reason": "Applies equilibrium equations to a loaded beam schematic.",
                "marking_scheme": [
                    {"point": "Moment equation about A", "marks": 5},
                    {"point": "Vertical force equilibrium", "marks": 5},
                ],
                "model_answer_note": "Take moments about hinge A first.",
            }
        )

    monkeypatch.setattr(diagrams, "ollama_chat", fake_ollama)
    monkeypatch.setattr(diagrams, "gemini_available", lambda: False)
    from app.main import app

    with TestClient(app) as c:
        yield c


def test_describe_diagram_upload_solver_and_word_image_export(diag_client):
    # 1. Mode 'describe': faculty describes beam -> Matplotlib PNG + SymPy verified values
    r_desc = diag_client.post(
        "/api/v1/factory/diagram-question",
        json={
            "paper_id": "paper_001",
            "co_id": "CO2",
            "marks": 10,
            "blooms_level": 3,
            "mode": "describe",
            "description": "Simply supported 6m beam AB with 24 kN load at 2m from A. Find reactions.",
        },
    )
    assert r_desc.status_code == 200, r_desc.text
    opt_desc = r_desc.json()
    assert opt_desc["image_data_url"].startswith("data:image/png;base64,")
    assert "R_Ay = 16" in opt_desc["solver_summary"]
    assert "R_B = 8" in opt_desc["solver_summary"]
    assert sum(p["marks"] for p in opt_desc["card"]["marking_scheme"]) == 10

    # 2. Mode 'upload': faculty uploads complex diagram PNG -> SymPy-verified solvable parameters
    up_img = _sample_png_data_url()
    r_up = diag_client.post(
        "/api/v1/factory/diagram-question",
        json={
            "paper_id": "paper_001",
            "co_id": "CO3",
            "marks": 10,
            "blooms_level": 4,
            "mode": "upload",
            "description": "Assign solvable W, theta, mu values for upward impending motion and solve P.",
            "uploaded_image_data_url": up_img,
        },
    )
    assert r_up.status_code == 200, r_up.text
    opt_up = r_up.json()
    assert opt_up["image_data_url"].startswith("data:image/png;base64,")
    assert "Verified solvable (SymPy)" in opt_up["solver_summary"]
    assert "P_pull =" in opt_up["solver_summary"]

    # 3. Save diagram question into Q6 and verify Word (.docx) embeds the picture inside the table!
    r_save = diag_client.put(
        "/api/v1/papers/paper_001/questions",
        json={
            "question_id": "Q6",
            "patch": {
                "text": opt_desc["text"],
                "marks": 10,
                "co_id": "CO2",
                "blooms_level": 3,
                "source": "new",
                "card": opt_desc["card"],
                "image_data_url": opt_desc["image_data_url"],
                "solver_summary": opt_desc["solver_summary"],
            },
        },
    )
    assert r_save.status_code == 200
    assert r_save.json()["questions"]["Q6"]["image_data_url"].startswith("data:image/png;base64,")

    docx_res = diag_client.get("/api/v1/papers/paper_001/export?format=docx")
    assert docx_res.status_code == 200
    doc = Document(io.BytesIO(docx_res.content))
    assert len(doc.inline_shapes) >= 1
