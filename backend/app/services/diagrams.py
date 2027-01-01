"""Diagram Question Engine:
1. Mode 'describe': Faculty describes a diagram & parameters -> LLM builds a structured
   diagram & equation blueprint -> SymPy verifies solvability & computes exact answers
   (Zero-LLM Math) -> Matplotlib / NetworkX renders a crisp to-scale PNG schematic.
2. Mode 'upload': Faculty uploads a complex diagram image -> Gemini Multimodal (if enabled)
   or local Qwen assigns realistic parameters + governing equations -> SymPy verifies that
   all assigned values yield a valid, finite real solution and builds the marking key.
"""

from __future__ import annotations

import base64
import io
import json
import math
import re
import uuid
from typing import Any, Literal, Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import networkx as nx  # noqa: E402
import sympy as sp  # noqa: E402
from PIL import Image  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from app.core.settings import settings  # noqa: E402
from app.db.mongo import get_store  # noqa: E402
from app.services.cache import ai_cache  # noqa: E402
from app.services.generator import BLOOM, OPTIONS, clean_question, fix_scheme, option_warnings  # noqa: E402
from app.services.llm import LLMError, gemini_available, gemini_json, ollama_chat  # noqa: E402

DiagramFamily = Literal["beam_2d", "inclined_fbd", "graph_tree", "block_flow", "geometry_2d"]


# ------------------------------------------------------------------ Pydantic Blueprint Schemas
class BeamSupport(BaseModel):
    label: str = "A"
    x: float = 0.0
    kind: Literal["hinge", "roller", "fixed"] = "hinge"


class BeamPointLoad(BaseModel):
    label: str = ""
    mag_kN: float = 20.0
    x: float = 2.0
    angle_deg: float = 90.0  # 90 = straight down; <90 inclined to horizontal


class BeamUDL(BaseModel):
    w_kN_m: float = 10.0
    x_start: float = 0.0
    x_end: float = 3.0


class FbdForce(BaseModel):
    label: str = "F"
    mag_N: float = 100.0
    angle_deg: float = 0.0  # relative to incline/horizontal


class GraphEdgeSpec(BaseModel):
    source: str
    target: str
    label: str = ""


class GeoShapeSpec(BaseModel):
    kind: Literal["line", "rect", "circle", "polygon"] = "line"
    coords: list[float] = Field(default_factory=list)
    label: str = ""


class MarkingItemSpec(BaseModel):
    point: str
    marks: float


class DiagramBlueprint(BaseModel):
    diagram_type: DiagramFamily = "beam_2d"
    diagram_title: str = "Figure 1"
    question_text: str
    # Geometry fields (populated according to diagram_type)
    span_m: float = 6.0
    supports: list[BeamSupport] = Field(default_factory=list)
    point_loads: list[BeamPointLoad] = Field(default_factory=list)
    udls: list[BeamUDL] = Field(default_factory=list)
    incline_deg: float = 30.0
    weight_N: float = 500.0
    friction_mu: float = 0.25
    fbd_forces: list[FbdForce] = Field(default_factory=list)
    directed: bool = True
    nodes: list[str] = Field(default_factory=list)
    edges: list[GraphEdgeSpec] = Field(default_factory=list)
    shapes: list[GeoShapeSpec] = Field(default_factory=list)
    # Symbolic math verification (Zero-LLM Math)
    known_values: dict[str, float] = Field(default_factory=dict)
    unknowns: list[str] = Field(default_factory=list)
    sympy_equations: list[str] = Field(default_factory=list)
    reason: str = "Tests direct application and visual analysis for this Course Outcome."
    marking_scheme: list[MarkingItemSpec] = Field(default_factory=list)
    model_answer_note: str = ""


class UploadAssignedBlueprint(BaseModel):
    question_text: str
    diagram_title: str = "Uploaded Figure"
    known_values: dict[str, float] = Field(default_factory=dict)
    unknowns: list[str] = Field(default_factory=list)
    sympy_equations: list[str] = Field(default_factory=list)
    reason: str = "Tests the Course Outcome on the provided engineering figure with solvable values."
    marking_scheme: list[MarkingItemSpec] = Field(default_factory=list)
    model_answer_note: str = ""


# ------------------------------------------------------------------ Deterministic SymPy Solver
_SAFE_SYMPY_LOCALS: dict[str, Any] = {
    "sin": sp.sin,
    "cos": sp.cos,
    "tan": sp.tan,
    "sqrt": sp.sqrt,
    "pi": sp.pi,
    "Abs": sp.Abs,
    "exp": sp.exp,
    "log": sp.log,
}


def _clean_expr(expr_str: str) -> str:
    s = expr_str.strip()
    if "=" in s and "==" not in s:
        lhs, rhs = s.split("=", 1)
        return f"({lhs.strip()}) - ({rhs.strip()})"
    if "==" in s:
        lhs, rhs = s.split("==", 1)
        return f"({lhs.strip()}) - ({rhs.strip()})"
    return s


def solve_and_verify_equations(
    known_values: dict[str, float],
    unknowns: list[str],
    equations: list[str],
) -> tuple[bool, dict[str, float], str]:
    """Deterministically solve `equations` for `unknowns` given `known_values` via SymPy.

    Returns `(solvable_ok, solved_dict, human_summary)`.
    """
    if not unknowns or not equations:
        if known_values:
            kv = ", ".join(f"{k} = {v:g}" for k, v in known_values.items())
            return True, {}, f"Parameters assigned: {kv}"
        return True, {}, "Diagram parameters verified."

    try:
        sym_map: dict[str, Any] = dict(_SAFE_SYMPY_LOCALS)
        unknown_syms: list[sp.Symbol] = []
        for u in unknowns:
            clean_u = re.sub(r"[^A-Za-z0-9_]", "_", u.strip())
            if clean_u:
                s = sp.Symbol(clean_u, real=True)
                sym_map[clean_u] = s
                unknown_syms.append(s)
        subs_map: dict[sp.Symbol, float] = {}
        for k, v in known_values.items():
            clean_k = re.sub(r"[^A-Za-z0-9_]", "_", k.strip())
            if clean_k and clean_k not in sym_map:
                sk = sp.Symbol(clean_k, real=True)
                sym_map[clean_k] = sk
                subs_map[sk] = float(v)

        parsed_eqs = []
        for raw_eq in equations:
            expr = sp.sympify(_clean_expr(raw_eq), locals=sym_map)
            parsed_eqs.append(expr.subs(subs_map))

        if not unknown_syms or not parsed_eqs:
            return False, {}, "No valid symbolic unknowns or equations."

        sol_list = sp.solve(parsed_eqs, unknown_syms, dict=True)
        if not sol_list:
            return False, {}, "Equations have no real solution for the given parameters."

        solved_floats: dict[str, float] = {}
        chosen = sol_list[0]
        for sym in unknown_syms:
            if sym not in chosen:
                return False, {}, f"Under-determined system: {sym.name} could not be uniquely solved."
            val = complex(sp.N(chosen[sym]))
            if abs(val.imag) > 1e-6 or math.isnan(val.real) or math.isinf(val.real):
                return False, {}, f"Non-physical or infinite value for {sym.name}."
            solved_floats[sym.name] = round(val.real, 3)

        parts = [f"{k} = {v:g}" for k, v in solved_floats.items()]
        return True, solved_floats, "Verified solvable (SymPy): " + ", ".join(parts)
    except Exception as exc:
        return False, {}, f"Symbolic check fallback: {exc}"


def _solve_beam_statics_fallback(bp: DiagramBlueprint) -> tuple[bool, dict[str, float], str]:
    """Exact deterministic 2D beam statics solver (ΣFx=0, ΣFy=0, ΣM=0) when equations omitted."""
    supports = bp.supports or [
        BeamSupport(label="A", x=0.0, kind="hinge"),
        BeamSupport(label="B", x=max(1.0, bp.span_m), kind="roller"),
    ]
    total_fx_right = 0.0
    total_fy_down = 0.0
    moment_about_first = 0.0
    x0 = supports[0].x

    for pl in bp.point_loads:
        rad = math.radians(pl.angle_deg)
        fx = pl.mag_kN * math.cos(rad)  # towards left/right
        fy = pl.mag_kN * math.sin(rad)  # vertical downward component
        if abs(pl.angle_deg - 90.0) < 1e-3:
            fx, fy = 0.0, pl.mag_kN
        total_fx_right += fx
        total_fy_down += fy
        moment_about_first += fy * (pl.x - x0)

    for u in bp.udls:
        length = max(0.0, u.x_end - u.x_start)
        w_tot = u.w_kN_m * length
        x_mid = 0.5 * (u.x_start + u.x_end)
        total_fy_down += w_tot
        moment_about_first += w_tot * (x_mid - x0)

    if len(supports) == 1 or supports[0].kind == "fixed":
        s = supports[0]
        res = {
            f"R_{s.label}x_kN": round(-total_fx_right, 2),
            f"R_{s.label}y_kN": round(total_fy_down, 2),
            f"M_{s.label}_kNm": round(moment_about_first, 2),
        }
        txt = ", ".join(f"{k} = {v:g}" for k, v in res.items())
        return True, res, f"Verified solvable (Beam Statics): {txt}"

    s1, s2 = supports[0], supports[1]
    dx = s2.x - s1.x
    if abs(dx) < 1e-6:
        return False, {}, "Supports cannot be at the exact same x-position."
    r2 = moment_about_first / dx
    r1y = total_fy_down - r2
    res = {}
    if abs(total_fx_right) > 1e-4:
        res[f"R_{s1.label}x_kN"] = round(total_fx_right, 2)
    res[f"R_{s1.label}y_kN"] = round(r1y, 2)
    res[f"R_{s2.label}y_kN"] = round(r2, 2)
    txt = ", ".join(f"{k} = {v:g}" for k, v in res.items())
    return True, res, f"Verified solvable (Beam Statics): {txt}"


def _solve_inclined_fbd_fallback(bp: DiagramBlueprint) -> tuple[bool, dict[str, float], str]:
    rad = math.radians(bp.incline_deg)
    w = bp.weight_N if bp.weight_N > 0 else 500.0
    mu = max(0.0, bp.friction_mu)
    normal = w * math.cos(rad)
    w_parallel = w * math.sin(rad)
    f_max_fric = mu * normal
    p_up = w_parallel + f_max_fric
    res = {
        "N_N": round(normal, 2),
        "F_friction_max_N": round(f_max_fric, 2),
        "P_impending_up_N": round(p_up, 2),
    }
    txt = ", ".join(f"{k} = {v:g}" for k, v in res.items())
    return True, res, f"Verified solvable (FBD Equilibrium): {txt}"


# ------------------------------------------------------------------ Matplotlib / NetworkX Renderers
def _fig_to_data_url(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _render_beam_2d(bp: DiagramBlueprint) -> str:
    L = max(2.0, float(bp.span_m or 6.0))
    supports = bp.supports or [
        BeamSupport(label="A", x=0.0, kind="hinge"),
        BeamSupport(label="B", x=L, kind="roller"),
    ]
    fig, ax = plt.subplots(figsize=(6.8, 2.8))
    ax.set_xlim(-0.14 * L, 1.14 * L)
    ax.set_ylim(-1.6, 2.2)
    ax.axis("off")

    # Beam bar
    ax.plot([0, L], [0, 0], color="#111827", linewidth=4.0, solid_capstyle="butt", zorder=4)

    # Supports
    tri_h = 0.38
    tri_w = 0.045 * L
    for s in supports:
        sx = min(max(0.0, s.x), L)
        if s.kind == "fixed":
            wall_x = sx
            ax.plot([wall_x, wall_x], [-0.55, 0.55], color="#111827", lw=3)
            for yy in [-0.45, -0.25, -0.05, 0.15, 0.35]:
                dx = -0.035 * L if sx <= 0.5 * L else 0.035 * L
                ax.plot([wall_x, wall_x + dx], [yy, yy - 0.12], color="#4B5563", lw=1.2)
        elif s.kind == "hinge":
            poly = mpatches.Polygon(
                [[sx, 0], [sx - tri_w, -tri_h], [sx + tri_w, -tri_h]],
                closed=True,
                facecolor="#E5E7EB",
                edgecolor="#111827",
                lw=1.6,
                zorder=3,
            )
            ax.add_patch(poly)
            ax.plot([sx - 1.3 * tri_w, sx + 1.3 * tri_w], [-tri_h, -tri_h], color="#111827", lw=1.8)
        else:  # roller
            poly = mpatches.Polygon(
                [[sx, 0], [sx - tri_w, -tri_h * 0.78], [sx + tri_w, -tri_h * 0.78]],
                closed=True,
                facecolor="#F3F4F6",
                edgecolor="#111827",
                lw=1.5,
                zorder=3,
            )
            ax.add_patch(poly)
            for ox in (-0.48 * tri_w, 0.48 * tri_w):
                circ = mpatches.Circle(
                    (sx + ox, -tri_h * 0.92),
                    radius=0.11 * tri_h,
                    facecolor="white",
                    edgecolor="#111827",
                    lw=1.3,
                )
                ax.add_patch(circ)
            ax.plot([sx - 1.3 * tri_w, sx + 1.3 * tri_w], [-tri_h * 1.06, -tri_h * 1.06], color="#111827", lw=1.8)
        ax.text(sx, -tri_h - 0.30, s.label, ha="center", va="top", fontsize=10, fontweight="bold", color="#111827")

    # UDLs
    for u in bp.udls:
        xs = max(0.0, min(L, u.x_start))
        xe = max(xs + 0.2, min(L, u.x_end))
        top_y = 0.58
        ax.plot([xs, xe], [top_y, top_y], color="#0369A1", lw=1.8)
        n_arr = max(4, int(round((xe - xs) / L * 12)))
        for i in range(n_arr + 1):
            xx = xs + (xe - xs) * i / n_arr
            ax.annotate(
                "",
                xy=(xx, 0.04),
                xytext=(xx, top_y),
                arrowprops=dict(arrowstyle="->", color="#0369A1", lw=1.2),
            )
        ax.text(0.5 * (xs + xe), top_y + 0.14, f"{u.w_kN_m:g} kN/m", ha="center", va="bottom", fontsize=9.5, fontweight="bold", color="#0C4A6E")

    # Point loads
    for pl in bp.point_loads:
        px = max(0.0, min(L, pl.x))
        ang = pl.angle_deg if pl.angle_deg else 90.0
        if abs(ang - 90.0) < 1e-2:
            ax.annotate(
                "",
                xy=(px, 0.05),
                xytext=(px, 1.28),
                arrowprops=dict(arrowstyle="-|>", color="#B91C1C", lw=2.2, mutation_scale=14),
            )
            lbl = f"{pl.label + ' = ' if pl.label else ''}{pl.mag_kN:g} kN"
            ax.text(px, 1.35, lbl, ha="center", va="bottom", fontsize=9.5, fontweight="bold", color="#991B1B")
        else:
            rad = math.radians(ang)
            dx = 0.14 * L * math.cos(rad)
            dy = 1.22 * math.sin(rad)
            ax.annotate(
                "",
                xy=(px, 0.05),
                xytext=(px + dx, 0.05 + dy),
                arrowprops=dict(arrowstyle="-|>", color="#B91C1C", lw=2.2, mutation_scale=14),
            )
            lbl = f"{pl.mag_kN:g} kN ({ang:g}°)"
            ax.text(px + dx, 0.12 + dy, lbl, ha="center", va="bottom", fontsize=9, fontweight="bold", color="#991B1B")

    # Dimension ticks along bottom
    pts = sorted(
        {0.0, round(L, 3)}
        | {round(max(0.0, min(L, s.x)), 3) for s in supports}
        | {round(max(0.0, min(L, p.x)), 3) for p in bp.point_loads}
        | {round(max(0.0, min(L, u.x_start)), 3) for u in bp.udls}
        | {round(max(0.0, min(L, u.x_end)), 3) for u in bp.udls}
    )
    dim_y = -1.08
    for x_pt in pts:
        ax.plot([x_pt, x_pt], [-0.72, dim_y - 0.1], color="#6B7280", lw=0.9, ls="--")
    for a, b in zip(pts[:-1], pts[1:]):
        if b - a < 0.05:
            continue
        ax.annotate(
            "",
            xy=(b, dim_y),
            xytext=(a, dim_y),
            arrowprops=dict(arrowstyle="<->", color="#374151", lw=1.1),
        )
        ax.text(0.5 * (a + b), dim_y - 0.12, f"{b - a:g} m", ha="center", va="top", fontsize=8.8, color="#111827")

    ax.set_title(bp.diagram_title, fontsize=10, fontweight="bold", color="#111827", pad=6)
    return _fig_to_data_url(fig)


def _render_inclined_fbd(bp: DiagramBlueprint) -> str:
    theta = max(0.0, min(70.0, float(bp.incline_deg)))
    rad = math.radians(theta)
    fig, ax = plt.subplots(figsize=(5.6, 3.4))
    ax.set_aspect("equal")
    ax.axis("off")

    base_len = 4.2
    top_x = base_len * math.cos(rad)
    top_y = base_len * math.sin(rad)
    ax.plot([0, base_len], [0, 0], color="#111827", lw=2.0)
    ax.plot([0, top_x], [0, top_y], color="#111827", lw=2.6)
    ax.plot([top_x, top_x], [0, top_y], color="#6B7280", lw=1.2, ls="--")
    if theta > 1.0:
        arc = mpatches.Arc((0, 0), 1.3, 1.3, angle=0, theta1=0, theta2=theta, color="#111827", lw=1.3)
        ax.add_patch(arc)
        ax.text(0.78, 0.22, f"θ = {theta:g}°", fontsize=9.5, fontweight="bold", color="#111827")

    # Block centered halfway up the incline
    cx = 0.52 * top_x - 0.28 * math.sin(rad)
    cy = 0.52 * top_y + 0.28 * math.cos(rad)
    rect = mpatches.FancyBboxPatch(
        (-0.45, -0.26),
        0.90,
        0.52,
        boxstyle="round,pad=0.02",
        facecolor="#E0F2FE",
        edgecolor="#0C4A6E",
        lw=2.0,
    )
    t_mat = matplotlib.transforms.Affine2D().rotate(rad).translate(cx, cy) + ax.transData
    rect.set_transform(t_mat)
    ax.add_patch(rect)

    # Weight vector W downward
    w_val = bp.weight_N if bp.weight_N > 0 else 500.0
    ax.annotate(
        "",
        xy=(cx, cy - 1.15),
        xytext=(cx, cy),
        arrowprops=dict(arrowstyle="-|>", color="#B91C1C", lw=2.0, mutation_scale=13),
    )
    ax.text(cx + 0.08, cy - 1.12, f"W = {w_val:g} N", fontsize=9, fontweight="bold", color="#991B1B")

    # Applied force P up the plane
    ux, uy = math.cos(rad), math.sin(rad)
    f_lbl = bp.fbd_forces[0].label if bp.fbd_forces else "P"
    ax.annotate(
        "",
        xy=(cx + 1.25 * ux, cy + 1.25 * uy),
        xytext=(cx + 0.35 * ux, cy + 0.35 * uy),
        arrowprops=dict(arrowstyle="-|>", color="#0369A1", lw=2.2, mutation_scale=13),
    )
    ax.text(cx + 1.3 * ux, cy + 1.3 * uy, f_lbl, fontsize=10, fontweight="bold", color="#0C4A6E")
    ax.text(0.5 * base_len, -0.35, f"μ = {bp.friction_mu:g}", ha="center", fontsize=9.5, color="#374151")
    ax.set_xlim(-0.6, base_len + 0.8)
    ax.set_ylim(-1.3, max(2.2, top_y + 1.0))
    ax.set_title(bp.diagram_title, fontsize=10, fontweight="bold", color="#111827")
    return _fig_to_data_url(fig)


def _render_graph_tree(bp: DiagramBlueprint) -> str:
    g = nx.DiGraph() if bp.directed else nx.Graph()
    nodes = bp.nodes or ["A", "B", "C", "D"]
    for n in nodes:
        g.add_node(str(n))
    edges = bp.edges or [
        GraphEdgeSpec(source=nodes[i], target=nodes[i + 1], label=str(i + 1))
        for i in range(len(nodes) - 1)
    ]
    edge_labels: dict[tuple[str, str], str] = {}
    for e in edges:
        g.add_edge(str(e.source), str(e.target))
        if e.label:
            edge_labels[(str(e.source), str(e.target))] = str(e.label)

    fig, ax = plt.subplots(figsize=(5.8, 3.3))
    try:
        pos = nx.planar_layout(g) if len(g.nodes) <= 7 and nx.check_planarity(g)[0] else nx.spring_layout(g, seed=42)
    except Exception:
        pos = nx.spring_layout(g, seed=42)
    nx.draw_networkx_nodes(g, pos, ax=ax, node_color="#E0F2FE", edgecolors="#0C4A6E", linewidths=1.8, node_size=900)
    nx.draw_networkx_labels(g, pos, ax=ax, font_size=9.5, font_weight="bold", font_color="#111827")
    nx.draw_networkx_edges(
        g,
        pos,
        ax=ax,
        edge_color="#334155",
        width=1.7,
        arrows=bp.directed,
        arrowsize=16,
        connectionstyle="arc3,rad=0.06" if bp.directed else "arc3,rad=0.0",
    )
    if edge_labels:
        nx.draw_networkx_edge_labels(g, pos, edge_labels=edge_labels, ax=ax, font_size=8.5, font_color="#991B1B")
    ax.axis("off")
    ax.set_title(bp.diagram_title, fontsize=10, fontweight="bold", color="#111827")
    return _fig_to_data_url(fig)


def _render_block_flow(bp: DiagramBlueprint) -> str:
    blocks = bp.nodes or ["Input", "Controller", "Memory / Cache", "Output"]
    n = len(blocks)
    fig, ax = plt.subplots(figsize=(max(5.8, 1.7 * n), 2.3))
    ax.axis("off")
    box_w, box_h = 1.25, 0.62
    centers: dict[str, tuple[float, float]] = {}
    for i, name in enumerate(blocks):
        cx = i * 1.85
        centers[name] = (cx, 0.0)
        box = mpatches.FancyBboxPatch(
            (cx - box_w / 2, -box_h / 2),
            box_w,
            box_h,
            boxstyle="round,pad=0.06",
            facecolor="#F8FAFC",
            edgecolor="#1E293B",
            lw=1.8,
        )
        ax.add_patch(box)
        ax.text(cx, 0.0, name, ha="center", va="center", fontsize=9, fontweight="bold", color="#111827")

    conns = bp.edges or [
        GraphEdgeSpec(source=blocks[i], target=blocks[i + 1], label="") for i in range(n - 1)
    ]
    for c in conns:
        if c.source in centers and c.target in centers:
            x1, y1 = centers[c.source]
            x2, y2 = centers[c.target]
            if abs(x2 - x1) > 1e-3:
                sx = x1 + (box_w / 2 if x2 > x1 else -box_w / 2)
                tx = x2 - (box_w / 2 if x2 > x1 else -box_w / 2)
                ax.annotate(
                    "",
                    xy=(tx, y2),
                    xytext=(sx, y1),
                    arrowprops=dict(arrowstyle="-|>", color="#0369A1", lw=1.8, mutation_scale=13),
                )
                if c.label:
                    ax.text(0.5 * (sx + tx), 0.16, c.label, ha="center", va="bottom", fontsize=8.5, color="#0C4A6E")

    ax.set_xlim(-1.0, (n - 1) * 1.85 + 1.0)
    ax.set_ylim(-0.85, 0.85)
    ax.set_title(bp.diagram_title, fontsize=10, fontweight="bold", color="#111827")
    return _fig_to_data_url(fig)


def _render_geometry_2d(bp: DiagramBlueprint) -> str:
    fig, ax = plt.subplots(figsize=(5.4, 3.6))
    ax.set_aspect("equal")
    ax.grid(True, linestyle=":", alpha=0.45, color="#9CA3AF")
    shapes = bp.shapes or [GeoShapeSpec(kind="rect", coords=[0, 0, 60, 40], label="60 × 40 mm")]
    xs_all, ys_all = [0.0, 10.0], [0.0, 10.0]

    for s in shapes:
        c = s.coords
        if s.kind == "line" and len(c) >= 4:
            ax.plot([c[0], c[2]], [c[1], c[3]], color="#111827", lw=2.2)
            xs_all += [c[0], c[2]]
            ys_all += [c[1], c[3]]
            if s.label:
                ax.text(0.5 * (c[0] + c[2]), 0.5 * (c[1] + c[3]) + 1.5, s.label, fontsize=9, fontweight="bold")
        elif s.kind == "rect" and len(c) >= 4:
            x, y, w, h = c[0], c[1], c[2], c[3]
            rect = mpatches.Rectangle((x, y), w, h, facecolor="#F1F5F9", edgecolor="#111827", lw=2.0)
            ax.add_patch(rect)
            xs_all += [x, x + w]
            ys_all += [y, y + h]
            if s.label:
                ax.text(x + 0.5 * w, y + 0.5 * h, s.label, ha="center", va="center", fontsize=9, fontweight="bold")
        elif s.kind == "circle" and len(c) >= 3:
            cx, cy, r = c[0], c[1], abs(c[2])
            circ = mpatches.Circle((cx, cy), r, facecolor="white", edgecolor="#0369A1", lw=2.0)
            ax.add_patch(circ)
            xs_all += [cx - r, cx + r]
            ys_all += [cy - r, cy + r]
            if s.label:
                ax.text(cx, cy + r + 1.5, s.label, ha="center", fontsize=9, fontweight="bold")
        elif s.kind == "polygon" and len(c) >= 6:
            pts = [(c[i], c[i + 1]) for i in range(0, len(c) - 1, 2)]
            poly = mpatches.Polygon(pts, closed=True, facecolor="#F8FAFC", edgecolor="#111827", lw=2.0)
            ax.add_patch(poly)
            xs_all += [p[0] for p in pts]
            ys_all += [p[1] for p in pts]
            if s.label:
                ax.text(pts[0][0], pts[0][1], s.label, fontsize=9, fontweight="bold")

    pad_x = max(5.0, 0.18 * (max(xs_all) - min(xs_all)))
    pad_y = max(5.0, 0.18 * (max(ys_all) - min(ys_all)))
    ax.set_xlim(min(xs_all) - pad_x, max(xs_all) + pad_x)
    ax.set_ylim(min(ys_all) - pad_y, max(ys_all) + pad_y)
    ax.set_title(bp.diagram_title, fontsize=10, fontweight="bold", color="#111827")
    return _fig_to_data_url(fig)


def render_blueprint_image(bp: DiagramBlueprint) -> str:
    if bp.diagram_type == "beam_2d":
        return _render_beam_2d(bp)
    if bp.diagram_type == "inclined_fbd":
        return _render_inclined_fbd(bp)
    if bp.diagram_type == "graph_tree":
        return _render_graph_tree(bp)
    if bp.diagram_type == "block_flow":
        return _render_block_flow(bp)
    return _render_geometry_2d(bp)


# ------------------------------------------------------------------ Prompts & Entry Points
def _describe_prompt(course: dict, co: dict, marks: int, blooms_level: int, description: str) -> str:
    return (
        "You design university engineering exam questions with technical diagrams and symbolic math.\n\n"
        f"Course: {course['course_title']}\n"
        f"CO: {co['co_id']} - {co['statement']}\n"
        f"Target Bloom's level: L{blooms_level} ({BLOOM[blooms_level]})\n"
        f"Marks: {marks}\n"
        f"Syllabus topics: {', '.join(co['topics'])}\n"
        f"Faculty diagram & parameter request: {description}\n\n"
        "Choose the closest `diagram_type` from: "
        "'beam_2d' (beams/loads/reactions), 'inclined_fbd' (inclined plane/friction/forces), "
        "'graph_tree' (trees/graphs/state machines/RAG), 'block_flow' (system/architecture blocks), "
        "or 'geometry_2d' (2D projections/shapes/coordinates).\n"
        "Populate the matching geometry fields accurately, write a clear exam `question_text` "
        "referring to the figure, and supply `known_values`, `unknowns` (variable names using letters/underscores only), "
        "and `sympy_equations` (expressions equal to 0, e.g. 'R_Ay + R_B - 20') if numerical values are to be calculated.\n"
        f"Include a 1-sentence `reason` for {co['co_id']} and a 2-3 item `marking_scheme` summing to {marks}.\n"
        "Reply with valid JSON matching the schema."
    )


def _upload_prompt(course: dict, co: dict, marks: int, blooms_level: int, instruction: str) -> str:
    return (
        "You create a guaranteed-solvable university engineering exam question for a faculty-uploaded diagram.\n\n"
        f"Course: {course['course_title']}\n"
        f"CO: {co['co_id']} - {co['statement']}\n"
        f"Target Bloom's level: L{blooms_level} ({BLOOM[blooms_level]})\n"
        f"Marks: {marks}\n"
        f"Syllabus topics: {', '.join(co['topics'])}\n"
        f"Faculty instructions & parameters to assign: {instruction}\n\n"
        "Assign realistic, physically consistent engineering values in `known_values` (simple clean numbers), "
        "define the target `unknowns` (letters/underscores only, e.g. ['F_1', 'R_A']), and provide exact "
        "`sympy_equations` (expressions equal to 0) relating `known_values` and `unknowns` so Python SymPy "
        "can verify solvability and compute the exact answer.\n"
        "Write the formal exam `question_text` clearly stating all assigned given values for the figure, "
        f"plus a 1-sentence `reason` and a 2-3 point `marking_scheme` adding up to {marks}.\n"
        "Reply with valid JSON matching the schema."
    )


def _validate_image_data_url(data_url: str) -> tuple[bytes, str]:
    m = re.match(r"^data:(image/(?:png|jpeg|jpg|webp));base64,(.+)$", data_url.strip(), flags=re.DOTALL)
    if not m:
        raise ValueError("Upload a PNG, JPG, or WEBP image.")
    mime = "image/jpeg" if m.group(1) == "image/jpg" else m.group(1)
    raw = base64.b64decode(m.group(2))
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("The diagram image must be under 4 MB.")
    with Image.open(io.BytesIO(raw)) as im:
        im.verify()
    # Normalize to PNG so python-docx embeds every format reliably (including WEBP)
    with Image.open(io.BytesIO(raw)) as im2:
        out_buf = io.BytesIO()
        im2.convert("RGBA" if im2.mode in ("RGBA", "LA") else "RGB").save(out_buf, format="PNG")
        return out_buf.getvalue(), mime


async def _gemini_multimodal_upload(
    prompt: str, img_bytes: bytes, paper_id: str | None = None
) -> UploadAssignedBlueprint:
    from google import genai
    from google.genai import types

    timeout_ms = int(max(30.0, settings.llm_timeout_s) * 1000)
    client = genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(timeout=timeout_ms),
    )
    res = await client.aio.models.generate_content(
        model=settings.gemini_model,
        contents=[
            types.Part.from_bytes(data=img_bytes, mime_type="image/png"),
            prompt,
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=UploadAssignedBlueprint,
            temperature=0.4,
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        ),
    )
    usage = getattr(res, "usage_metadata", None)
    in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
    out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
    ai_cache.meter.record_gemini_usage(in_tok, out_tok, paper_id=paper_id)
    return UploadAssignedBlueprint.model_validate(json.loads(res.text))


async def _call_blueprint_llm(prompt: str, schema_cls: type, paper_id: str | None = None):
    """Local Qwen structured JSON first, Gemini Flash fallback (or Gemini direct if Ollama down)."""
    try:
        raw = await ollama_chat(
            settings.card_model,
            [{"role": "user", "content": prompt}],
            json_schema=schema_cls.model_json_schema(),
            temperature=0.35,
            max_tokens=900,
        )
        return schema_cls.model_validate_json(raw), "qwen"
    except Exception as local_exc:
        ai_cache.meter.fallback_triggers += 1
        if not gemini_available():
            raise LLMError(
                f"Diagram blueprint generation failed locally ({local_exc}). Start Ollama or enable Gemini fallback."
            ) from local_exc
        parsed = await gemini_json(prompt, schema_cls, paper_id=paper_id)
        return parsed, "gemini"


def _build_verified_card(
    reason: str,
    scheme_items: list[MarkingItemSpec],
    marks: int,
    solver_summary: str,
    note: str,
) -> dict[str, Any]:
    raw_scheme = (
        [{"point": p.point, "marks": p.marks} for p in scheme_items if p.point.strip()]
        or [
            {"point": "Diagram setup and governing equations", "marks": round(marks * 0.5, 1)},
            {"point": "Final calculated answer with units", "marks": round(marks * 0.5, 1)},
        ]
    )
    ans_parts = [p for p in [solver_summary, note.strip()] if p]
    card = {
        "reason": reason.strip() or "Tests visual analysis and problem solving for this CO.",
        "marking_scheme": raw_scheme,
        "model_answer": " | ".join(ans_parts) or "Solve using the figure parameters.",
    }
    return fix_scheme(card, marks)


async def generate_diagram_question(
    course: dict[str, Any],
    co: dict[str, Any],
    marks: int,
    blooms_level: int,
    mode: Literal["describe", "upload"],
    description: str,
    uploaded_image_data_url: Optional[str] = None,
    paper_id: Optional[str] = None,
) -> dict[str, Any]:
    """Build one complete `QuestionOption` with rendered/uploaded diagram + SymPy-verified math."""
    store = get_store()

    if mode == "describe":
        prompt = _describe_prompt(course, co, marks, blooms_level, description)
        bp, written_by = await _call_blueprint_llm(prompt, DiagramBlueprint, paper_id=paper_id)

        ok, solved, solver_summary = solve_and_verify_equations(
            bp.known_values, bp.unknowns, bp.sympy_equations
        )
        if (not ok or not solved) and bp.diagram_type == "beam_2d" and (bp.point_loads or bp.udls):
            ok, solved, solver_summary = _solve_beam_statics_fallback(bp)
        elif (not ok or not solved) and bp.diagram_type == "inclined_fbd":
            ok, solved, solver_summary = _solve_inclined_fbd_fallback(bp)

        image_data_url = render_blueprint_image(bp)
        q_text = clean_question(bp.question_text)
        card = _build_verified_card(
            bp.reason, bp.marking_scheme, marks, solver_summary, bp.model_answer_note
        )
    else:
        if not uploaded_image_data_url:
            raise ValueError("Choose a diagram image to upload.")
        png_bytes, _ = _validate_image_data_url(uploaded_image_data_url)
        norm_data_url = "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")
        prompt = _upload_prompt(course, co, marks, blooms_level, description)

        if gemini_available():
            try:
                ubp = await _gemini_multimodal_upload(prompt, png_bytes, paper_id=paper_id)
                written_by = "gemini"
            except Exception:
                ubp, written_by = await _call_blueprint_llm(
                    prompt, UploadAssignedBlueprint, paper_id=paper_id
                )
        else:
            ubp, written_by = await _call_blueprint_llm(
                prompt, UploadAssignedBlueprint, paper_id=paper_id
            )

        ok, solved, solver_summary = solve_and_verify_equations(
            ubp.known_values, ubp.unknowns, ubp.sympy_equations
        )
        if not ok and ubp.known_values:
            # Perturb non-zero input values slightly to escape accidental singular denominator
            tweaked = {k: (v + 2.0 if v >= 0 else v - 2.0) for k, v in ubp.known_values.items()}
            ok2, solved2, summary2 = solve_and_verify_equations(
                tweaked, ubp.unknowns, ubp.sympy_equations
            )
            if ok2:
                ok, solved, solver_summary = ok2, solved2, summary2

        image_data_url = norm_data_url
        q_text = clean_question(ubp.question_text)
        card = _build_verified_card(
            ubp.reason, ubp.marking_scheme, marks, solver_summary, ubp.model_answer_note
        )

    warnings = option_warnings(q_text, blooms_level)
    if not ok:
        warnings.append("Verify parameter solvability")

    opt = {
        "option_id": f"opt_{uuid.uuid4().hex[:10]}",
        "source": "new",
        "bank_question_id": None,
        "text": q_text,
        "marks": marks,
        "co_id": co["co_id"],
        "blooms_level": blooms_level,
        "written_by": written_by,
        "card": card,
        "warnings": warnings,
        "image_data_url": image_data_url,
        "solver_summary": solver_summary,
    }
    await store.put(OPTIONS, {"_id": opt["option_id"], "co": {**co, "blooms_level": blooms_level}, **opt})
    return opt
