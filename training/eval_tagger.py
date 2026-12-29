"""
Section 6 & 12 Proof Script: Benchmarks CO matching (`BAAI/bge-small-en-v1.5`) and
Bloom's tagging (`phoenix28/bloom-taxonomy-classifier` vs Verb List vs Hybrid) on
real PICT faculty-tagged exam questions.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.ml.tagger import suggest_blooms, suggest_cos  # noqa: E402


def evaluate_subset(label: str, questions: list[dict], courses_map: dict) -> dict:
    by_course: dict[str, list[dict]] = {}
    for q in questions:
        by_course.setdefault(q["course_code"], []).append(q)

    total = len(questions)
    co_top1 = 0
    co_top2_close = 0
    co_top2_any = 0

    bloom_exact: dict[str, int] = {"model": 0, "verbs": 0, "hybrid": 0}
    bloom_within1: dict[str, int] = {"model": 0, "verbs": 0, "hybrid": 0}

    for c_code, qs in by_course.items():
        c_info = courses_map[c_code]
        outcomes = [
            {
                "co_id": cid,
                "statement": cdata["statement"],
                "blooms_level": cdata["blooms_level"],
                "topics": cdata["topics"],
            }
            for cid, cdata in c_info["outcomes"].items()
        ]

        for q in qs:
            true_co = q["co_id"]
            raw_blooms: list[int] = q.get("raw_blooms", [q["blooms_level"]])

            cos_close = suggest_cos(q["text"], outcomes, close_gap=0.05)
            cos_wide = suggest_cos(q["text"], outcomes, close_gap=1.0)

            if cos_close[0] == true_co:
                co_top1 += 1
                co_top2_close += 1
                co_top2_any += 1
            else:
                if true_co in cos_close:
                    co_top2_close += 1
                if true_co in cos_wide[:2]:
                    co_top2_any += 1

            for m in ("model", "verbs", "hybrid"):
                pred_b = suggest_blooms(q["text"], mode=m)  # type: ignore[arg-type]
                if pred_b in raw_blooms:
                    bloom_exact[m] += 1
                    bloom_within1[m] += 1
                elif any(abs(pred_b - tb) <= 1 for tb in raw_blooms):
                    bloom_within1[m] += 1

    return {
        "subset": label,
        "num_questions": total,
        "co_top1_exact": f"{co_top1}/{total} ({100 * co_top1 / total:.1f}%)",
        "co_top2_within_0.05_gap": f"{co_top2_close}/{total} ({100 * co_top2_close / total:.1f}%)",
        "co_top2_unconditional": f"{co_top2_any}/{total} ({100 * co_top2_any / total:.1f}%)",
        "blooms_exact": {
            m: f"{bloom_exact[m]}/{total} ({100 * bloom_exact[m] / total:.1f}%)"
            for m in ("model", "verbs", "hybrid")
        },
        "blooms_within_pm1": {
            m: f"{bloom_within1[m]}/{total} ({100 * bloom_within1[m] / total:.1f}%)"
            for m in ("model", "verbs", "hybrid")
        },
    }


def main() -> None:
    data_path = REPO_ROOT / "training" / "data" / "pict_tagged_questions.json"
    dataset = json.loads(data_path.read_text(encoding="utf-8"))
    courses = dataset["courses"]
    all_qs = dataset["questions"]
    core_52 = [q for q in all_qs if q.get("eval_core")]

    coa_10 = [q for q in core_52 if q["course_code"] == "1303102"][:10]
    ds_10 = [q for q in core_52 if q["course_code"] == "1303101"][:10]
    dm_10 = [q for q in core_52 if q["course_code"] == "1303103"][:10]
    slice_30 = coa_10 + ds_10 + dm_10

    res_30 = evaluate_subset(
        "PICT Core CE 30-Question Benchmark (10 COA + 10 DS + 10 DM)", slice_30, courses
    )
    res_52 = evaluate_subset(
        "All 52 Official PICT Core CE Questions (COA + DS + DM)", core_52, courses
    )
    res_106 = evaluate_subset("All 106 PICT End-Sem Questions (6 Papers)", all_qs, courses)

    report = {"benchmark_30": res_30, "core_52": res_52, "all_106": res_106}
    print(json.dumps(report, indent=2))

    out_path = REPO_ROOT / "training" / "data" / "tagger_benchmark_results.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
