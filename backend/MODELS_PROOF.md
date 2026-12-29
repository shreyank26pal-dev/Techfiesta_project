# Feature 2 (Role 1: Models) — Official Benchmark & Judge Proof Scorecard

> **Date:** 29 Dec 2026  
> **Active Locked Demo Model (`settings.py`):** `qwen3.5:4b` (Local Ollama, Apache 2.0, `think=False`)  
> **Fallback Model:** Gemini Flash (`google-genai`, labelled `written_by="gemini"`)

---

## 1. Blind 10-CO Evaluation Result (Faculty + Team Scored — Section 7 & 12)

Evaluated blindly (`Option A` vs `Option B` shuffled per question) across **10 unseen Semester-4 PICT COs** (`Software Engineering`, `DBMS`, `Operating Systems`):

| # | Course & Unseen CO | Team + Faculty Pick | Winning Model | Notes |
|---|---|---|---|---|
| 1 | Software Engineering — CO1 (L4, 6M) | **Option A** | `qwen3.5:4b` | Strong Use Case + Activity diagram + SRS scenario |
| 2 | Software Engineering — CO2 (L3, 8M) | **Option B** | **`obe-qwen35` (v1)** | Clear FP + COCOMO-II phrasing (base model invented `k=5`) |
| 3 | Software Engineering — CO3 (L6, 8M) | **Option B** | `qwen3.5:4b` | True L6 modular design + pattern refactoring scenario |
| 4 | DBMS — CO1 (L6, 10M) | **Option A** | `qwen3.5:4b` | Clean ER-to-3NF design without FD typos |
| 5 | DBMS — CO2 (L3, 8M) | **Option B** | **`obe-qwen35` (v1)** | Authentic PICT multi-query + PL/SQL stored procedure style |
| 6 | DBMS — CO3 (L3, 6M) | **Option A** | `qwen3.5:4b` | Accurate MongoDB schema + CRUD + aggregation pipeline |
| 7 | DBMS — CO4 (L2, 5M) | **Option A** | `qwen3.5:4b` | Covered both 2PL serializability and crash atomicity |
| 8 | Operating Systems — CO1 (L4, 10M) | **Option A** | `qwen3.5:4b` | Analyzed FCFS vs RR + FIFO vs LRU page faults |
| 9 | Operating Systems — CO2 (L4, 6M) | **Option B** | `qwen3.5:4b` | Compared FIFO, SSTF, SCAN, C-SCAN seek time & fragmentation |
| 10 | Operating Systems — CO3 (L6, 8M) | **Option A** | `qwen3.5:4b` | True L6 design using `fork`, `exec`, `wait`, `signal` & file calls |

- **Final Blind Score:** **`qwen3.5:4b` = 8 / 10** vs **`obe-qwen35` (v1, 130 Sem-3 Qs) = 2 / 10**.
- **Engineering Decision (per Section 7 rule `>= 7/10`):** Lock **`qwen3.5:4b`** as primary writer + card generator for the 31 Dec demo.
  - **Extra Bonus of Locking `qwen3.5:4b`:** Both new-question generation and justification cards now share **one single 3.3 GB model in RAM** — zero model-swapping overhead on the laptop!
  - **Why `v1` scored `2/10` & How `v2` Improves Later:** `v1` trained on only 130 Sem-3 questions (94 real ESE + 36 syllabus-derived, zero Sem-4 courses). In January (T2), retraining on 400–800 FY–TY PICT papers with `train_on_responses_only` hot-swaps via 1 config variable (`QUESTION_MODEL=obe-qwen35`) with zero Backend/Frontend changes.

---

## 2. Section 12 Metrics Summary (Ready for Judges)

| Section 12 Proof Item | Measured Result | Target |
|---|---|---|
| **CO Tagging (`bge-small-en-v1.5`) — 30 PICT Qs** | **27/30 (90.0%) Top-1** · **29/30 (96.7%) within `0.05` gap** *(47/52 = 90.4% Top-1 & 51/52 = 98.1% across all 52 Core CE Qs)* | Report real number |
| **Bloom's Tagging (`hybrid` vs `phoenix28`) — 30 PICT Qs** | **`hybrid`: 21/30 (70.0%) exact, 26/30 (86.7%) ±1** *(vs `phoenix28` alone: 46.7%)* | Report real number |
| **Fine-Tuned v1 vs Normal `qwen3.5:4b` (10 Unseen COs)** | **2 / 10** (`obe-qwen35` v1) vs **8 / 10** (`qwen3.5:4b`, faculty + team blind review) → kept `qwen3.5:4b` | Report real number honestly |
| **Qwen Speed on Demo Laptop (`i5-13500H` CPU, 16 GB RAM)** | **`7.42s – 8.50s` per question** · **`20.69s` per justification card** | Under 60s each |
| **Gemini Fallback (`gemini-3.8-flash`)** | **Verified Live (`34.15s`, `written_by="gemini"`, `sum_warn=False`, `lvl_warn=False`)** | Works when Ollama stops |
| **Cost Meter (Measured on Live Fallback)** | **217 in / 1,564 out tokens = `₹1.085` per Gemini call** *(₹0 for local Qwen & tagging)* | Compare with ₹2 est. |
| **Unit Tests (`pytest`)** | **21 / 21 Passed (`27.04s`)** | 100% pass |
