# Team 2 Integration Bridge (SQL OBE Backend ↔ MongoDB Question Setting Service)

**Your Service:** Question Generation, Alignment & Question Paper Setting (`MongoDB` + Python API on port `8001`)  
**Team 1 Service:** Core Auth, POs/PSOs, `1.1 CO Setting`, `1.2 CO-PO Mapping`, Sorted Document Upload & Conversion (`SQLite/Postgres` on port `8000`)

---

## 1. Canonical IDs (Must Match Across Both Databases)
Always store these exact IDs in your MongoDB documents:
- Primary Team 1 Next.js (`guru-ui`) course IDs: `"cs301-2026"` (`CO1`–`CO6`), `"cs302-2026"`, `"cs303-2026"`, `"cs301-2025"`
- Legacy/EE01 demo course ID: `"course-cs301"` (`CO1`–`CO5`, `"co-cs301-co1"` .. `"co-cs301-co5"`)
- Always fetch live COs dynamically from `/cos` before generating or tagging questions.

---

## 2. Endpoints Team 2 Calls on Port `8000`

*(In local dev, include headers `X-Demo-User-Id: fac-101`, `X-Demo-Role: FACULTY`, `X-Demo-Name: Dr. Ananya Kulkarni` — or `hod-201` / `HOD`)*

1. **Fetch Finalized Course Outcomes (`1.1`):**
   ```http
   GET http://127.0.0.1:8000/api/v1/obe/courses/cs301-2026/cos
   ```
2. **Fetch Full CO–PO–PSO Matrix & Validation Status (`1.2`):**
   ```http
   GET http://127.0.0.1:8000/api/v1/obe/co-po-mapping/courses/cs301-2026
   ```
3. **Fetch Documents Routed Directly to Assessment Alignment (`2.1`):**
   ```http
   GET http://127.0.0.1:8000/api/v1/obe/courses/cs301-2026/documents?target_destination=2.1_ASSESSMENT_ALIGNMENT
   ```
4. **Read Parsed Text/Tables of a Routed Document:**
   ```http
   GET http://127.0.0.1:8000/api/v1/obe/documents/{doc_id}
   ```
5. **Convert Any Document to `json` / `md` / `pdf` / `xlsx`:**
   ```http
   POST http://127.0.0.1:8000/api/v1/obe/documents/{doc_id}/convert?target_format=json
   ```

---

## 3. Shared Dual-Model LLM Routing (Qwen + Gemini)
Both Team 1 and Team 2 follow the same simultaneous routing split (`backend/app/shared/llm_client.py` + `doc_converter.py`):
- **Text-only workloads (`has_images_or_diagrams == false` / `recommended_llm == "qwen"`):** Run locally via **Ollama `qwen3.5:4b`** (`OLLAMA_URL=http://127.0.0.1:11434`, `think: false`), with automatic Gemini fallback if Ollama is unreachable.
- **Diagram / image workloads (`has_images_or_diagrams == true` / `recommended_llm == "gemini"`):** `parse_document_bytes` inspects PDF embedded images (`get_images()`), dense vector drawings (`get_drawings()`), scanned pages, DOCX media, and uploaded `.png`/`.jpg` images, attaches `diagram_pages` + `diagram_previews_b64`, and routes directly to **Gemini multimodal**.

---

## 4. Frontend Proxy Already Configured
`frontend/vite.config.ts` already routes `/api/v1/qp/*` → `http://127.0.0.1:8001` so Team 2's MongoDB endpoints appear inside the same React UI without CORS issues.
