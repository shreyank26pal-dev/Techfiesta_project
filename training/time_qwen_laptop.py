"""
Section 6 & 12 Laptop Speed Test:
Times 1 new question (Prompt 1) and 1 justification card (Prompt 2) on local Ollama (`think=False`)
and prints exact latency + automatic demo configuration advice.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.core.settings import settings  # noqa: E402
from app.services.generator import local_card, prompt_new  # noqa: E402
from app.services.llm import ollama_chat  # noqa: E402


async def main() -> None:
    pict_path = REPO_ROOT / "backend" / "app" / "data" / "pict_sy_courses.json"
    courses = json.loads(pict_path.read_text(encoding="utf-8"))
    course = courses[0]  # Computer Organization & Architecture
    co = course["outcomes"][2]  # CO3 Memory Systems

    print(f"Testing Ollama @ {settings.ollama_url}")
    print(f"Writer model: {settings.question_model} | Card model: {settings.card_model} | think=False")

    p1 = (
        prompt_new(course, co, marks=6)
        + "\nKeep it concise (2-4 lines, single exam question, no preamble)."
    )
    t0 = time.perf_counter()
    q_text = await ollama_chat(
        settings.question_model,
        [{"role": "user", "content": p1}],
        temperature=0.5,
        max_tokens=160,
    )
    t_q = round(time.perf_counter() - t0, 2)
    print(f"\n[1] New Question Time: {t_q}s (< 60s target)")
    print(f"    Output: {q_text}")

    t1 = time.perf_counter()
    card = await local_card(co, marks=6, question=q_text)
    t_card = round(time.perf_counter() - t1, 2)
    print(f"\n[2] Justification Card Time: {t_card}s (< 60s target)")
    print(f"    Card JSON: {json.dumps(card, indent=2)}")

    if t_q > 25 or t_card > 25:
        print(
            "\nRECOMMENDATION (CPU Laptop): Set NEW_QUESTIONS_PER_REQUEST=2 in .env and load cards on click."
        )
    else:
        print("\nRECOMMENDATION: Speed is fast enough to keep NEW_QUESTIONS_PER_REQUEST=3.")


if __name__ == "__main__":
    asyncio.run(main())
