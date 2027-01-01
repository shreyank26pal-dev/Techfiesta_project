"""Unit tests for Diagram Question Engine ('describe' & 'upload' modes + Word .docx embed)."""

from __future__ import annotations

import base64
import io
import json

import pytest
from docx import Document
from fastapi.testclient import TestClient
from PIL import Image

import networkx as nx

from app.db.mongo import MemoryStore, set_store
from app.services import diagrams
from app.services.diagrams import (
    DiagramBlueprint,
    EntitySpec,
    GateSpec,
    GraphEdgeSpec,
    MarkingItemSpec,
    RelationshipSpec,
    ResistorSpec,
    TransitionSpec,
    _build_verified_card,
    _evaluate_logic_fallback,
    _norm_name,
    _solve_circuit_dc_fallback,
    _tree_positions,
    graphviz_ready,
    solve_and_verify_equations,
)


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


def test_norm_name_strips_llm_json_blobs():
    assert _norm_name("50") == "50"
    assert _norm_name("  P1 ") == "P1"
    # Escaped-JSON blob (what the LLM actually emitted) reduces to its id
    assert _norm_name('{\\"id\\": \\"20\\", \\"label\\": \\"Grandchild of P_30, Left\\"}') == "20"
    assert _norm_name('{"id": "40", "label": "leaf"}') == "40"
    assert _norm_name('{"label": "root"}') == "root"
    assert _norm_name("{not json at all") == ""


def test_tree_positions_root_above_children_left_before_right():
    g = nx.DiGraph()
    for s, t in [("50", "30"), ("50", "70"), ("30", "20"), ("30", "40"), ("70", "60"), ("70", "80")]:
        g.add_edge(s, t)
    pos = _tree_positions(g)
    assert pos is not None
    assert pos["50"][1] > pos["30"][1] > pos["20"][1]  # root on top, grandchild lowest
    assert pos["20"][0] < pos["40"][0] < pos["60"][0] < pos["80"][0]  # left-to-right order kept
    # A graph with a cycle is not laid out as a tree
    g.add_edge("80", "50")
    assert _tree_positions(g) is None


def test_graph_tree_render_survives_json_blob_nodes():
    bp = DiagramBlueprint(
        diagram_type="graph_tree",
        question_text="Traverse the tree.",
        nodes=["50", "30", "70", '{\\"id\\": \\"20\\", \\"label\\": \\"Grandchild\\"}'],
        edges=[
            GraphEdgeSpec(source="50", target="30"),
            GraphEdgeSpec(source="50", target="70"),
            GraphEdgeSpec(source='{"id": "30"}', target="20"),
        ],
    )
    url = diagrams.render_blueprint_image(bp)
    assert url.startswith("data:image/png;base64,")


def test_verified_card_drops_junk_scheme_and_parameter_dump_answer():
    card = _build_verified_card(
        reason="Tests tree traversal for CO1.",
        scheme_items=[
            MarkingItemSpec(point="}", marks=0.5),
            MarkingItemSpec(point="All three traversals listed correctly", marks=1.5),
        ],
        marks=2,
        solver_summary="Parameters assigned: root_node_id = 50",
        note="Inorder: 20 30 40 50 60 70 80.",
    )
    points = [p["point"] for p in card["marking_scheme"]]
    assert "}" not in points
    assert "Parameters assigned" not in card["model_answer"]
    assert "Inorder" in card["model_answer"]

    # Without a note there is still no parameter dump shown as the answer
    card2 = _build_verified_card(
        reason="r",
        scheme_items=[],
        marks=4,
        solver_summary="Parameters assigned: root_node_id = 50",
        note="",
    )
    assert "Parameters assigned" not in card2["model_answer"]
    # Real solver results keep top billing
    card3 = _build_verified_card(
        reason="r",
        scheme_items=[],
        marks=4,
        solver_summary="Verified solvable (SymPy): R_A = 20",
        note="",
    )
    assert "Verified solvable" in card3["model_answer"]


def test_circuit_dc_solver_series_parallel():
    bp = DiagramBlueprint(
        diagram_type="circuit_dc",
        question_text="Find the total resistance and currents.",
        source_V=12.0,
        circuit_groups=[
            [ResistorSpec(label="R1", ohms=2.0)],
            [ResistorSpec(label="R2", ohms=6.0), ResistorSpec(label="R3", ohms=3.0)],
        ],
    )
    ok, solved, summary = _solve_circuit_dc_fallback(bp)
    assert ok is True
    assert solved["R_total_ohm"] == 4.0
    assert solved["I_total_A"] == 3.0
    assert solved["I_R3_A"] == 2.0
    assert "Circuit Laws" in summary
    # Renders with real schematic symbols, not circles
    assert diagrams.render_blueprint_image(bp).startswith("data:image/png;base64,")


def test_logic_gates_truth_table_and_render():
    bp = DiagramBlueprint(
        diagram_type="logic_gates",
        question_text="Write the Boolean expression for output Y.",
        circuit_inputs=["A", "B", "C"],
        gates=[
            GateSpec(id="G1", kind="and", inputs=["A", "B"]),
            GateSpec(id="G2", kind="or", inputs=["G1", "C"]),
        ],
        output_gate="G2",
    )
    ok, solved, summary = _evaluate_logic_fallback(bp)
    assert ok is True
    # (A AND B) OR C is true for 5 of 8 rows
    assert solved["true_rows"] == 5.0
    assert "5 of 8" in summary
    assert diagrams.render_blueprint_image(bp).startswith("data:image/png;base64,")

    # A cycle is rejected, not looped forever
    bad = DiagramBlueprint(
        diagram_type="logic_gates",
        question_text="q",
        circuit_inputs=["A"],
        gates=[GateSpec(id="G1", kind="and", inputs=["G2", "A"]), GateSpec(id="G2", kind="not", inputs=["G1"])],
        output_gate="G2",
    )
    bad_ok, _, _ = _evaluate_logic_fallback(bad)
    assert bad_ok is False


@pytest.mark.skipif(not graphviz_ready(), reason="Graphviz program not installed")
def test_automata_and_er_render_with_graphviz():
    dfa = DiagramBlueprint(
        diagram_type="automata",
        question_text="Which strings does this DFA accept?",
        states=["q0", "q1", "q2"],
        transitions=[
            TransitionSpec(source="q0", target="q1", label="0"),
            TransitionSpec(source="q1", target="q2", label="1"),
            TransitionSpec(source="q2", target="q0", label="0,1"),
        ],
        start_state="q0",
        accept_states=["q2"],
    )
    assert diagrams.render_blueprint_image(dfa).startswith("data:image/png;base64,")

    er = DiagramBlueprint(
        diagram_type="er_diagram",
        question_text="Map this ER diagram to relational tables.",
        entities=[
            EntitySpec(name="Student", attributes=["roll_no", "name"], key="roll_no"),
            EntitySpec(name="Course", attributes=["code", "title"], key="code"),
        ],
        relationships=[RelationshipSpec(name="Enrolls", left="Student", right="Course", cardinality="M:N")],
    )
    assert diagrams.render_blueprint_image(er).startswith("data:image/png;base64,")


def test_automata_falls_back_without_graphviz(monkeypatch):
    monkeypatch.setattr(diagrams, "_DOT_PATH", None)
    dfa = DiagramBlueprint(
        diagram_type="automata",
        question_text="q",
        states=["q0", "q1"],
        transitions=[TransitionSpec(source="q0", target="q1", label="a")],
        start_state="q0",
        accept_states=["q1"],
    )
    assert diagrams.render_blueprint_image(dfa).startswith("data:image/png;base64,")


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
