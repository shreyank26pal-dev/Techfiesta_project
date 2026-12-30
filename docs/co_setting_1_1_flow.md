# Feature 1.1 — `CO Setting` Processing Flow & Tech Architecture

**Scope:** Core Feature `1.1 - CO Setting` (under `1 - Mapping CO/PO/PSO`)  
**Incorporates:**  
- Mandatory `PO + PSO` input + **at least 1 of 4 optional inputs** (`older CO attainment`, `syllabus`, `guiding prompt`, `current CO draft`)  
- Optional first-view diagnostics on currently reviewed COs  
- Multiple CO draft options + **Bloom's verb highlight** + **grammar/phrasing hover explanations**  
- **Vague verb & multi-outcome ("packed CO") flagging** + **bottom-to-top Bloom progression check**  
- **Prospective Impact Preview** before final approval (Sharmad's requirement)  
- **Recursive refinement** (NL modification prompt + Bloom-level target) with **terminate-at-any-step** to add into the final CO list

---

## Part 1: The Processing Flow ("On Paper")

```mermaid
flowchart TD
    In1["Mandatory Input: POs + PSOs"] --> Gate{"Step 1: Validate >= 1 Optional Input"}
    In2["Optional Inputs: Older Attainment / Syllabus / Guiding Prompt / Current Draft"] --> Gate

    Gate -->|"Has Current CO Draft"| FirstDiag["Step 2A: First-View Optional Diagnostics"]
    Gate -->|"Generate / Improve"| Context["Step 2B: Full-Context Syllabus + pgvector RAG (NBA Policy & Past COs)"]

    FirstDiag --> Context
    Context --> Gen["Step 3: Generate Multiple CO Draft Options"]
    Gen --> Ling["Step 4: Linguistic, Bloom Climb & Anti-Vagueness Engine"]
    Ling --> Preview["Step 5: Prospective Impact Preview"]

    Preview --> UI["Step 6: Interactive Review UI (Drafts + Verb/Grammar Hover + Impact)"]
    UI -->|"Terminate & Accept"| Save["Step 7: Commit COs to Approved List -> Ready for 1.2 CO-PO Mapping"]
    UI -->|"Refine Further"| Refine["Inputs: NL Modification Prompt + Optional Bloom Target"]
    Refine --> Gen
```

### Step-by-Step Breakdown (What Happens at Each Stage)

1. **Step 1 — Input Ingestion & Validation Gate**
   - Load `PO1–PO12` and `PSO1–PSO3` definitions from DB/NBA importer.
   - Accept any subset (minimum 1) of: Syllabus document, Older CO attainment sheet, Guiding prompt, or Current CO draft.
   - Extract raw text, tables, and numerical attainment baselines into a normalized JSON bundle.
2. **Step 2 — Context Assembly (First-View Diagnostics + Dual Context / RAG)**
   - *If `current_co_draft` is present:* Immediately run Step 4 diagnostics in the **first view** before any generation so the teacher sees existing flaws right away.
   - *Retrospective analysis:* Summarize which COs had low attainment last year (e.g., `CO3 = 48%`) and extract syllabus units/hours/topics using **Full-Context Extraction** (no chunking loss).
   - *Institutional & Policy RAG (`pgvector`):* Retrieve top-$k$ relevant clauses from **NBA/AICTE manuals** and **past approved department COs** (with their attainment outcomes) for compliant, consistent phrasing.
3. **Step 3 — Multi-Option CO Draft Generation**
   - Generate **2–3 distinct CO draft options** per CO (or full CO set): e.g., *Conservative Rewrite*, *Balanced Bloom Climb*, and *Applied/Industry-Focused*.
   - Every generated draft includes per-token phrasing rationales (*why* those exact words were chosen).
4. **Step 4 — Hybrid Diagnostics: Bloom's, Grammar, Vagueness & Progression**
   - **Action Verb & Bloom Level:** Identify the primary verb and classify `L1 Remember` → `L6 Create`.
   - **Vague Word Flagging:** Flag banned weak verbs (`understand`, `know`, `learn`, `grasp`, `appreciate`).
   - **Packed-CO ("Multi-Outcome") Flagging:** Flag COs cramming 2+ distinct outcomes into one sentence (`"Understand X and design Y and evaluate Z"`), suggesting a clean split.
   - **Grammar & Phrasing Span Highlights:** Produce exact character offsets (`start`, `end`) + hover explanation + 1-click rewrite fix.
   - **Course-Wide Bloom Progression Check:** Verify `CO1 → COn` scales upward from lower Bloom levels to higher levels (e.g., `L2 → L3 → L4 → L5`), flagging flat or inverted sequences.
5. **Step 5 — Prospective Impact Preview (Pre-Approval Simulation)**
   - Before the teacher locks a CO change, compute and preview:
     - **Historical Question/Bank Drift:** How far the new CO drifted semantically from the old CO (warns if existing QP tags will break).
     - **Projected PO/PSO Shift:** Which POs gain/lose alignment based on the new cognitive level.
     - **Predicted Student Difficulty Signal:** Cross-checks the new Bloom target against `older_co_attainment_rates` (e.g., raising a historically weak 48% CO from `L2` to `L5` triggers a scaffolding warning).
6. **Step 6 — Recursive Refinement Loop (With Instant Exit)**
   - Teacher can either:
     - **Terminate immediately** at any point → adds selected CO(s) in their current state to the course's finalized CO list (`status = APPROVED` or `DRAFT_READY`), OR
     - Provide a **natural-language modification prompt** + optional **Bloom level target** (e.g., *"Upgrade CO3 to L4 Analyze and focus on graph traversal"*) → restarts cleanly from **Step 3** on just the affected COs, preserving revision history.
7. **Step 7 — Persistence & Handoff to `1.2 CO–PO–PSO Mapping`**
   - Save finalized COs (`statement`, `bloom_level`, `diagnostics_json`, `prospective_preview`, `revision_history`) to PostgreSQL so `1.2` can immediately run internal AI mapping & tab-autocomplete.

---

## Part 2: Exact Tech, Models & Frameworks Per Step

| Step | **How** It Works (Method) | Specific Libraries / Models / Frameworks | Why This (vs. Alternatives) |
|---|---|---|---|
| **1. Doc & Data Ingestion** | **PDF/DOCX:** Dual-pass layout + table extraction; OCR *only* on scanned pages.<br>**Excel/CSV:** Schema-normalized dataframe parsing.<br>**Validation:** Strict input-presence gate. | • `PyMuPDF (fitz)` (fast text)<br>• `pdfplumber` (syllabus unit tables)<br>• `python-docx` (Word syllabi)<br>• `RapidOCR` / `pytesseract` (scanned fallback)<br>• `Pandas` + `openpyxl` (older attainment)<br>• `Pydantic v2` (gate validation) | **Don't blindly use RAG on a 3-page syllabus!** A single syllabus (~2–4k tokens) fits cleanly inside the LLM prompt without losing unit structure from chunking. |
| **2. Dual Context & RAG Retrieval** | **Single syllabus (2–8 pages):** Full-context injection (lossless).<br>**Large multi-doc corpus (NBA SAR, AICTE policies, 50+ past courses):** Hybrid RAG (`vector + keyword`) returning top-$k$ citations. | • `pgvector` (built into Supabase Postgres — no separate Pinecone/Qdrant needed)<br>• `BAAI/bge-small-en-v1.5` (ONNX) or `text-embedding-004` (embeddings)<br>• `LlamaIndex` *(optional)* or direct SQL `pgvector` cosine + `tsvector` hybrid query | Avoids naive chunking on a short syllabus (which drops units/tables), while giving true grounded RAG over 100+ page NBA manuals and cross-course CO archives. |
| **3. Multi-Option CO Generation** | **Structured JSON Decoding:** Prompt passes PO/PSO + syllabus units + retrospective alerts + guiding prompt; model must output strict schema with per-option rationales. | • `google-genai` SDK (`gemini-2.5-flash` with `response_schema=PydanticModel`)<br>• *(Optional)* `LiteLLM` if swapping providers<br>• Prompt-hash SHA256 cache in Postgres/disk | Schema-enforced JSON eliminates broken markdown parsing. No heavy LangChain chain abstractions needed for a clean single-turn structured call. |
| **4A. Verb, Grammar & Vagueness Highlights** | **Deterministic NLP + Trie Lookup:** Tokenize, POS-tag, extract root verbs and `conj` clauses, compute exact character spans (`start_char`, `end_char`) for UI highlights. | • **`spaCy` (`en_core_web_sm`)** (POS tags, verb phrases, dependency tree to detect multi-outcome packed COs)<br>• **Custom Bloom + Vague-Verb JSON Lexicon** (~250 Bloom verbs + banned vague list)<br>• **`language-tool-python`** *(optional)* for deterministic grammar lint | **100% deterministic, <10ms, zero API cost**, and returns exact character indices for crisp hover spans (LLMs are notoriously inaccurate at exact char offsets). |
| **4B. Bloom Level Classification** | **Hybrid Classifier:** Rule verb match first; **local ONNX transformer** classifies cognitive intent when verbs are ambiguous or passive. | • **`ONNX Runtime` (`onnxruntime`)** running a quantized **`DistilBERT` / `MiniLM`** fine-tuned on Bloom's Taxonomy COs<br>• Fallback/tie-breaker: LLM cognitive check | Running your own small ONNX classifier locally gives ~15ms inference, zero GPU dependency, and strong hackathon engineering credibility ("custom ONNX model + explainable rules"). |
| **4C. Hover Explainability & Course Bloom Climb** | **Math Check + Rationale:** Deterministic monotonicity check (`L(CO_i)` trend across `CO1..CO5`) + LLM concise "Why phrased this way" tooltip text. | • Pure Python progression scorer (`NumPy` slope / monotonicity check)<br>• Gemini structured `hover_reason` field | Keeps numeric Bloom progression 100% deterministic while using LLM only for natural-language explanations. |
| **5. Prospective Impact Preview** | **Semantic Drift + Heuristic Projection:** Embed old vs. new CO to measure drift; project PO/PSO shift & attainment difficulty risk from historical marks. | • **`sentence-transformers` (`all-MiniLM-L6-v2` exported to ONNX)** + `NumPy` cosine similarity<br>• `Pandas` / `NumPy` attainment delta math | Fast local embeddings (<20ms) quantify *exactly* how much a CO rewrite changes meaning vs. last year's question bank. |
| **6. Recursive Refinement & State** | **Versioned Revision Stack:** Each refinement sends `{previous_draft, nl_prompt, bloom_target}` and pushes a new immutable snapshot onto the session stack. | • **Backend:** `FastAPI` + PostgreSQL JSONB revision stack *(or `LangGraph` `StateGraph` with Postgres checkpointer if you want explicit graph orchestration)*<br>• **Frontend:** React + custom span highlighter + `@floating-ui/react` (hover tooltips) | A Postgres JSONB revision stack (or lightweight `LangGraph`) lets teachers undo, compare Draft v1 vs v2, and terminate at any step cleanly. |

### Explicit RAG Architecture Boundary (Where RAG Is & Isn't Used)

| Corpus | Strategy | Why | Tech Stack |
|---|---|---|---|
| **Current Course Syllabus** *(2–8 pages)* | **No Chunked RAG — Full-Context Injection** | Top-$k$ chunking risks dropping a syllabus unit or splitting hour/topic tables; 2–4k tokens fit whole in prompt. | `PyMuPDF` + `pdfplumber` → full structured JSON in prompt |
| **NBA SAR Manual & AICTE Exam Reform Policy** *(100+ pages)* | **Hybrid RAG (`pgvector` + `tsvector`)** | Too large to inject every turn; retrieves exact PO indicators & Criterion 3/8 compliance clauses as citations. | `Supabase pgvector` + `BAAI/bge-small-en-v1.5` (ONNX) / `text-embedding-004` |
| **Past Approved Department COs & Attainment Archive** *(50+ courses)* | **Semantic RAG (`pgvector`)** | Retrieves phrasing patterns from related subjects alongside historical attainment rates for institutional consistency. | `Supabase pgvector` (`obe_co_archive_embeddings`) + metadata filter (`dept_id`) |
| **Reference Textbooks** *(used downstream in `2.2` / `6.3`)* | **Chunked Document RAG** | Enables checking textbook questions against COs across 500-page PDFs without blowing prompt limits. | `LlamaIndex` / `pgvector` section-aware chunking (`512` tokens, `64` overlap) |

---

## Part 3: Recommended JSON Contract for `1.1` UI ↔ Backend

```json
{
  "session_id": "uuid",
  "iteration": 2,
  "bloom_progression_check": {
    "levels": [2, 3, 3, 4, 5],
    "is_climbing": true,
    "warning": null
  },
  "draft_options": [
    {
      "option_id": "opt-a",
      "label": "Balanced Bloom Climb",
      "cos": [
        {
          "co_code": "CO3",
          "statement": "Implement stack and queue data structures to solve expression evaluation problems.",
          "bloom_level": "L3_APPLY",
          "highlights": [
            {
              "start": 0,
              "end": 9,
              "text": "Implement",
              "kind": "BLOOM_VERB",
              "tooltip": "L3 Apply verb replacing vague 'Understand'; directly measurable via coding/trace questions."
            }
          ],
          "flags": [],
          "prospective_preview": {
            "semantic_similarity_to_previous": 0.74,
            "question_bank_drift_risk": "LOW",
            "predicted_po_shift": { "PO1": 3, "PO2": 2, "PO3": 2 },
            "historical_difficulty_note": "Prior CO3 attainment was 48% — pair with Linked List prerequisite check."
          }
        }
      ]
    }
  ]
}
```

---

## Part 4: Practical Verdict — What to Use vs. Skip for Hackathon Speed
- **USE:** `PyMuPDF` + `pdfplumber`, `Pandas`, `Pydantic v2`, `spaCy` (`en_core_web_sm`), `ONNX Runtime` (`MiniLM` for prospective similarity + `BAAI/bge-small-en-v1.5` embeddings + optional Bloom classifier), `Supabase pgvector` (**RAG for NBA/AICTE manuals + historical CO archive + textbooks, NOT single short syllabi**), `Gemini Structured JSON`, and React + Floating UI.
- **SKIP:** Naive chunked RAG on 4-page syllabi, heavy `LangChain` chains (unnecessary over structured SDK calls; use `LangGraph` *only* if you want an explicit stateful refinement graph), standalone vector DBs like Pinecone/Milvus (`pgvector` in Supabase is enough), and GPU-heavy LLMs.
