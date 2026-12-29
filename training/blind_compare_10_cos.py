"""
Section 7 & 12 Blind 10-CO Model Comparison Script:
Runs `obe-qwen35` (fine-tuned), `qwen3.5:4b` (normal), and `Gemini` (if enabled) on 10 unseen Sem-4 COs,
anonymizes and randomizes the order as Option A / B (/ C), and saves:
  - training/data/blind_eval_sheet.md        (for 2 reviewers/teachers to score)
  - training/data/blind_eval_answer_key.json (hidden model mapping to compute X/10)
"""

from __future__ import annotations

import asyncio
import json
import random
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.core.settings import settings  # noqa: E402
from app.services.generator import prompt_new  # noqa: E402
from app.services.llm import ollama_chat  # noqa: E402


async def _gen_gemini_single(prompt: str) -> str:
    if not (settings.gemini_enabled and settings.gemini_api_key):
        return "[GEMINI_API_KEY not set]"
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=settings.gemini_api_key)
    resp = await client.aio.models.generate_content(
        model=settings.gemini_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.5,
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        ),
    )
    return (resp.text or "").strip()


async def main() -> None:
    unseen_path = REPO_ROOT / "training" / "data" / "unseen_10_cos.json"
    unseen_cos = json.loads(unseen_path.read_text(encoding="utf-8"))

    rng = random.Random(42)
    md_lines = [
        "# Blind 10-CO Question Comparison Sheet (Section 7 Go/No-Go Test)\n",
        "Score each option (1-5) on: **Fits CO**, **Right Bloom's Level**, **Correct**, **Clear**, and pick the best.\n",
    ]
    answer_key: dict[str, dict[str, str]] = {}

    prompts: list[tuple[dict, dict, str]] = []
    for item in unseen_cos:
        course = {"course_title": item["course_title"]}
        co = {
            "co_id": item["co_id"],
            "statement": item["statement"],
            "blooms_level": item["blooms_level"],
            "topics": item["topics"],
        }
        prompt = prompt_new(course, co, item["marks"])
        prompts.append((item, co, prompt))

    # Batch 1: All 10 fine-tuned obe-qwen35 calls while warm in RAM
    ft_outputs: list[str] = []
    t0 = time.perf_counter()
    for _, _, prompt in prompts:
        try:
            ft_q = await ollama_chat(
                "obe-qwen35",
                [{"role": "user", "content": prompt}],
                temperature=0.5,
                max_tokens=160,
            )
        except Exception as exc:
            ft_q = f"[obe-qwen35 unavailable: {exc}]"
        ft_outputs.append(ft_q)
    ft_avg_sec = round((time.perf_counter() - t0) / max(1, len(prompts)), 2)

    # Batch 2: All 10 base qwen3.5:4b calls while warm in RAM
    norm_outputs: list[str] = []
    t1 = time.perf_counter()
    for _, _, prompt in prompts:
        try:
            norm_p = prompt + "\nKeep it concise (2-4 lines, single exam question, no preamble)."
            norm_q = await ollama_chat(
                "qwen3.5:4b",
                [{"role": "user", "content": norm_p}],
                temperature=0.5,
                max_tokens=160,
            )
        except Exception as exc:
            norm_q = f"[qwen3.5:4b unavailable: {exc}]"
        norm_outputs.append(norm_q)
    norm_avg_sec = round((time.perf_counter() - t1) / max(1, len(prompts)), 2)

    print(f"Avg time per question -> obe-qwen35: {ft_avg_sec}s | qwen3.5:4b: {norm_avg_sec}s")

    for idx, ((item, co, prompt), ft_q, norm_q) in enumerate(
        zip(prompts, ft_outputs, norm_outputs), start=1
    ):
        gem_q = await _gen_gemini_single(prompt)
        candidates = [
            ("obe-qwen35", ft_q),
            ("qwen3.5:4b", norm_q),
        ]
        if not gem_q.startswith("[GEMINI_API_KEY"):
            candidates.append(("gemini", gem_q))

        rng.shuffle(candidates)
        labels = ["Option A", "Option B", "Option C"][: len(candidates)]

        co_key = f"Test_{idx}_{item['course_title']}_{co['co_id']}"
        answer_key[co_key] = {
            lbl: model_name for lbl, (model_name, _) in zip(labels, candidates)
        }

        md_lines.append(
            f"## {idx}. {item['course_title']} — {co['co_id']} (L{co['blooms_level']}, {item['marks']} Marks)"
        )
        md_lines.append(f"**CO:** {co['statement']}  ")
        md_lines.append(f"**Topics:** {', '.join(co['topics'])}\n")
        for lbl, (_, q_txt) in zip(labels, candidates):
            md_lines.append(f"- **{lbl}:** {q_txt}\n")
        md_lines.append("**Reviewer Winner (A / B):** ______\n\n---\n")

    sheet_path = REPO_ROOT / "training" / "data" / "blind_eval_sheet.md"
    key_path = REPO_ROOT / "training" / "data" / "blind_eval_answer_key.json"
    sheet_path.write_text("\n".join(md_lines), encoding="utf-8")
    key_path.write_text(json.dumps(answer_key, indent=2), encoding="utf-8")
    print(f"Wrote blind sheet -> {sheet_path}")
    print(f"Wrote secret key  -> {key_path}")


if __name__ == "__main__":
    asyncio.run(main())
