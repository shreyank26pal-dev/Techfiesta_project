# Unified AI-Powered Academic Intelligence Platform — Master Architecture & Implementation Plan (`plan.md`)

**Hackathon:** TechFiesta 2027 (Education Track)  
**Integrated Problem Statements:** **EE04** (Primary Foundation) + **EE07** (Early Warning) + **EE01** (Personalized Learning)  
**Team Size:** 6 Members (3 Pairs × 2 Members)  
**Document Purpose:** Single source of truth for system architecture, database schema, shared data contracts, API design, AI/ML boundaries, parallel development workflow, and hackathon execution roadmap.

---

## 1. Executive Summary

Engineering institutions generate vast academic data—syllabi, Course Outcomes (COs), question papers, student marksheets, and surveys—yet treat Outcome-Based Education (OBE) purely as a backward-looking compliance exercise done in disconnected spreadsheets. Meanwhile, struggling students are often identified too late (after end-semester results), and remediation is generic rather than tailored to underlying conceptual gaps.

We are building **AcadIQ** *(working platform name)*: a **single, unified AI-Powered Academic Intelligence Platform** built as a closed-loop ecosystem:

> **Curriculum → COs → Question Papers & Assessments → Student Marks → Deterministic CO/PO/PSO Attainment (EE04) → Explainable Student Risk & Prerequisite Gap Detection (EE07) → Adaptive Concept Graph & Personalized Learning (EE01) → Remedial Reassessment → Verified Improvement & Accreditation Evidence (EE07 & EE04)**

### Core Architectural Principles
1. **EE04 is the System of Record:** Course metadata, COs, POs/PSOs, approved mappings, question papers, and official student marks originate in EE04. Neither EE07 nor EE01 duplicates institutional records.
2. **Deterministic Math, Assistive AI:** All CO/PO/PSO attainment scores, threshold counts, and before/after deltas are calculated deterministically in Python/SQL. LLMs are strictly restricted to document extraction, Bloom's taxonomy classification, mapping suggestions, concept-tagging, exercise generation, and evidence-backed explanations—always gated by human-in-the-loop faculty approval before affecting official scores.
3. **Clear Provenance Separation:** Every metric in the UI and database explicitly distinguishes between **Observed Data** (official marks, logged quiz responses), **AI-Suggested Artifacts** (draft CO mappings, Bloom tags), and **Predicted/Estimated Indicators** (risk scores, inferred concept mastery).
4. **Modular Monolith for Parallel Speed:** A single FastAPI backend (`core` + 3 isolated domain modules), a single PostgreSQL/Supabase database (logical schema boundaries), and a single React/Vite/Tailwind SPA allow all 3 pairs to work concurrently without microservice deployment overhead.

---

## 2. Problem Statement Analysis (EE04, EE07, EE01)

| Dimension | EE04 – Intelligent OBE & CO–PO–PSO Analytics | EE07 – AI-Based Early Warning & Student Success | EE01 – AI-Powered Personalized Engineering Learning |
|---|---|---|---|
| **Core Pain Point** | Manual Excel mapping, inconsistent question-to-CO tagging, opaque Bloom's coverage, rigid calculation rules, tedious NBA/ABET report prep. | Reactive advising after failure; reliance on single exam totals; inability to see *why* a student is failing or track if tutoring actually worked. | Static one-size-fits-all remedial materials; students fail advanced topics (e.g., Trees/Stacks) due to unaddressed root gaps (e.g., Pointers/Arrays). |
| **Primary Users** | Course Coordinator, Faculty, HoD, IQAC, Admin | Faculty Advisors, HoD, Students (transparency view) | Students, Faculty (assigning/reviewing paths) |
| **Primary Inputs** | Syllabus PDFs, CO/PO/PSO definitions, Question Papers, Student Marksheets (CSV/XLSX/PDF), Indirect Surveys, Institution Rules. | EE04 student question-level marks, CO attainment trends, historical course records, optional attendance/LMS signals. | EE07 risk flags & weak COs, EE04 syllabus concepts, student diagnostic & quiz responses. |
| **Primary Outputs** | Approved CO–PO–PSO matrices, Bloom's/coverage audits, deterministic CO/PO/PSO scores, What-If simulations, Accreditation PDF/JSON reports. | Explainable Risk Tiers (Low/Med/High), Risk Evidence Breakdown, Concept/Prereq alerts, Remedial Assignments, Before/After Intervention Efficacy. | Knowledge Graph mastery state, Diagnosed root prerequisite gaps, Personalized Learning Path, Adaptive Quizzes, Reassessment Results. |
| **Role in Platform** | **Foundation & Data Backbone** | **Diagnostic & Intervention Orchestrator** | **Adaptive Remediation & Mastery Engine** |

---

## 3. Overall Product Vision & Objectives

### Vision
Transform OBE from static compliance paperwork into a live, explainable, closed-loop student success engine for engineering education.

### Strategic Objectives
1. **Automate OBE Workflows Safely:** Reduce faculty effort in CO–PO–PSO mapping and question paper auditing by >70% via AI extraction + 1-click review/approval.
2. **Respect Institutional Diversity:** Support configurable attainment formulas (target-threshold % levels vs. weighted averages, customizable direct/indirect weights, 0–3 correlation scales).
3. **Detect Risk Early & Explainably:** Move away from black-box dropout scores; surface multi-signal, CO-anchored risk reasons (e.g., *"Declining CO2 trend across CIA1→CIA2 + recurring Apply-level errors"*) without prematurely labeling students as failures.
4. **Diagnose Root Conceptual Gaps:** Link COs to a structured Concept Dependency Graph so struggling students are diagnosed upstream before receiving targeted micro-learning.
5. **Measure Real Impact (CQI):** Close the Continuous Quality Improvement loop by feeding EE01 reassessment outcomes back to EE07 (intervention efficacy) and EE04 (remedial effectiveness logs for accreditation).

---

## 4. Detailed Feature Breakdown by Module

### 4.1 Module 1: EE04 – Intelligent OBE & CO–PO–PSO Analytics (Foundation)
1. **Institutional & Academic Setup (Shared/Core + EE04):**
   - Manage Institutions, Departments, Programs, Semesters, Courses, Course Coordinator & Section Faculty assignments (`core_course_instructors`), and Student enrollments.
   - Configurable **OBE Attainment Rules Engine** per institution/program (direct/indirect weight split e.g. 80:20, target student score threshold e.g. 60%, Level 1/2/3 attainment slabs, `0/1/2/3` CO–PO correlation scaling formula).
2. **Role-Separated Course Setup, Lesson Plans & Document Ingestion:**
   - **Course Coordinator** uploads Syllabus PDF/DOCX and sets/locks canonical COs (`obe_course_outcomes`) and `0/1/2/3` CO–PO–PSO mappings; AI extracts COs, evaluates CO quality (measurability, action verbs, ambiguity), and suggests `1/2/3` correlation weights with NBA/ABET rationales.
   - **Section Faculty** inherit locked COs, build **CO-aligned Lesson Plans & Teaching Materials** (`obe_lesson_plans` — also reusable by EE01), upload Question Papers (PDF/image via PyMuPDF + OCR fallback), and upload Student Marksheets (CSV/XLSX/ERP export).
3. **AI-Assisted Question Mapping & Bloom's Classification:**
   - Extracts individual questions/sub-questions (`1a`, `1b`, `2a`...) with marks, classifies each question by **Bloom's Taxonomy Level** (Remember, Understand, Apply, Analyze, Evaluate, Create), and suggests **Question → CO** + **Question → Concept** mappings.
   - **Mandatory Human Review Gate:** All AI outputs enter as `AI_SUGGESTED`; Course Coordinator approves COs & CO–PO matrices, and Faculty approves Question–CO–Bloom tags before official calculation.
4. **Assessment Coverage & Quality Audit:**
   - Detects gaps: COs under-tested (<10% marks), Bloom's imbalance (e.g., 85% Remember/Understand in an engineering core course), or marks summation mismatches.
5. **Deterministic Cross-Section Attainment & Historical Analytics:**
   - Course Coordinator aggregates section marks across all batches of a course; Direct CO attainment (CIA1, CIA2, Labs, End-Sem) + Indirect CO attainment (course exit survey).
   - Deterministic PO/PSO attainment derived from approved `1/2/3` CO–PO–PSO matrix: `Σ(CO_attainment × weight) / Σ(weight)`.
   - Weak CO detection (below configurable target level, e.g., Level < 2.0 or < 60%) and multi-semester historical trend tracking across cohorts.
6. **HoD Action Plans, IQAC Audit & Differentiators:**
   - **What-If Attainment Simulator:** Interactive sliders to simulate *"If CO3 improves from 1.4 to 2.2 via remediation, how do PO1, PO2, and PSO1 change?"*
   - **HoD + Coordinator CQI Action Plans (`obe_cqi_action_plans`):** Replaces messy manual Excel sheets with structured corrective action plans tied to EE07/EE01 remediation outcomes, looping back into next semester's CO refinement.
   - **IQAC Institutional Audit & Accreditation Dossier:** IQAC verifies cross-department compliance and exports evidence-backed NBA/NAAC/Principal reports linking PO/PSO tables to syllabi, `1/2/3` mapping rationales, question papers, and verified CQI actions.

### 4.2 Module 2: EE07 – AI-Based Early Warning & Student Success System
1. **Multi-Signal & Cross-Semester Student Profiling:**
   - Aggregates question-level performance, CO-wise attainment per student, assessment trajectory (CIA1 → Quiz → CIA2 → Lab), and longitudinal cross-semester history (`/ews/students/{id}/trajectory` + prior prerequisite course grades).
2. **CO & Concept-Level Difficulty Detection:**
   - Identifies *which specific COs and underlying concepts* a student is failing rather than flagging a generic low total score.
   - Detects **persistent struggle patterns** (e.g., failing the same concept across multiple assessments or Bloom levels).
3. **Prerequisite-Gap Signaling:**
   - Cross-references weak current-course COs against prerequisite concepts/courses to hypothesize upstream gaps (passed to EE01 for diagnostic confirmation).
4. **Configurable Explainable Risk Engine (Low / Medium / High):**
   - Uses transparent, institutionally configurable criteria (`ews_risk_configs`: tier thresholds and signal weights) + trend slopes (minimum 2 data points required before raising High risk; single low quiz produces an `"Insufficient History / Early Watch"` notice, never a definitive risk label).
   - Outputs human-readable **Risk Evidence Cards** (contributing factors, exact observed data citations, confidence score, and explicit assumptions).
5. **Faculty / Advisor Success Dashboard:**
   - Cohort risk distribution, filterable by course, risk tier, weak CO, or persistent concept struggle.
   - Recommended targeted interventions (e.g., *"Assign EE01 Prerequisite Bridge: Pointers & Memory"*, *"Schedule 1:1 Office Hours"*, *"Peer Study Group"*).
6. **Intervention, Offline Session & Efficacy Tracking:**
   - Assign intervention → Track status (`Assigned`, `In Progress`, `Completed`, `Reassessed`) + log offline remedial sessions (`sessions_log`: date, attendance, faculty notes) → Trigger/Link EE01 reassessment → Compare **Before vs. After** CO/concept scores and compute cohort intervention success rates.

### 4.3 Module 3: EE01 – AI-Powered Personalized Engineering Learning
*Central Learning Cycle: **DIAGNOSE → RECOMMEND → ASSESS → ADAPT***
1. **Concept Dependency Knowledge Graph (NetworkX):**
   - Course concepts modeled as a directed prerequisite graph (`Prerequisite → Dependent Concept`), mapped directly to EE04 COs (`Concept ↔ CO`).
   - Built via curriculum seeding + AI-assisted extraction from EE04 syllabus, editable by faculty.
2. **Dynamic Learner Knowledge Profile:**
   - Tracks mastery probability/score (`0.0` to `1.0`) and confidence level per concept for every student.
   - Distinguishes **Observed Mastery** (from EE04 exam questions & EE01 quizzes) vs. **Inferred Status** (untested prerequisite).
3. **Root-Cause Prerequisite Diagnosis:**
   - When EE07 flags a weak CO/concept (e.g., *Stacks & Queues*), EE01 traverses upstream dependencies (*Linked Lists → Pointers → Arrays*) and launches a brief **Diagnostic Probe** to isolate the exact root gap.
4. **Personalized Learning Path Generator:**
   - Produces a step-by-step curriculum-aligned sequence: `[Root Prerequisite Refresh] → [Worked Engineering Example] → [Guided Practice] → [Target CO Mastery Check]`.
   - Includes **Explainable Recommendations** (*"Recommended because your score on CO2 (Linked Lists) was 38% and diagnostic Q2/Q3 showed pointer dereferencing errors"*).
5. **Adaptive Exercise & Formative Quiz Engine:**
   - AI generates engineering-context practice problems (conceptual MCQs, code/trace problems, numerical derivations) calibrated to Bloom's level and difficulty tier (`Foundational`, `Intermediate`, `Applied/Exam-Ready`).
   - Real-time **Difficulty Adaptation**: 2 consecutive correct answers step difficulty up; consecutive errors step down and surface targeted micro-hints/resources.
6. **Persistent Difficulty Detection & Escalation:**
   - If a student fails adaptive remediation repeatedly (`>= 3` attempts without mastery gain), flags `persistent_difficulty = true` back to EE07 so faculty can intervene manually.
7. **Adaptive Reassessment & Feedback Loop:**
   - Administers a post-path **Reassessment Quiz** aligned to the target weak CO; emits verified mastery delta and reassessment score back to EE07 and EE04 CQI logs.

---

## 5. Core End-to-End User Workflows

### Workflow 1: Institutional OBE Setup, Teaching, Ingestion & Attainment (EE04)
1. **Admin** sets up Institution, Department (CSE), Semester (Fall 2026), Program Outcomes (PO1–PO12, PSO1–PSO2), and Attainment/Risk Policies (e.g., Target ≥ 60%, Direct 80% / Indirect 20%), assigning a **Course Coordinator** and section **Faculty** to `CS301 – Data Structures`.
2. **Course Coordinator** uploads the Syllabus PDF; **EE04 AI Pipeline** extracts CO1–CO5, flags weak action verbs, generates draft **1/2/3 CO–PO–PSO correlation matrix** with rationales, and builds draft **Course Concept Nodes**. Coordinator adjusts weights and clicks **Lock & Publish COs**.
3. **Section Faculty** receive the locked COs, attach **CO-aligned Lesson Plans & Teaching Materials**, upload CIA-1/CIA-2 Question Papers (PDF), approve AI-suggested Question → CO & Bloom tags after reviewing coverage gaps, and upload section marksheets (CSV/ERP export).
4. **Course Coordinator** triggers course-wide aggregation; **EE04** **deterministically computes** student-level CO scores, class CO attainment, and weighted PO/PSO attainment, then emits `AssessmentProcessed`.

### Workflow 2: Early Warning Detection & Intervention Assignment (EE04 → EE07)
1. Upon marks ingestion in EE04, an internal `AssessmentProcessed` trigger invokes **EE07**.
2. **EE07** analyzes each student's CO-wise scores across assessments (CIA1 + CIA2 + Labs), computes trends, detects concept-level error clusters, and assigns an explainable risk tier (`Low` / `Medium` / `High`).
3. **Faculty/Advisor** opens the EE07 Risk Dashboard, sees `12 High Risk` and `18 Medium Risk` students, clicks a student (*e.g., Aarav Sharma — High Risk on CO3: Stacks & Queues*), and inspects the **Evidence Card** (CIA1 CO2: 45%, CIA2 CO3: 32%, declining slope -13%, prerequisite alert on Pointers/Linked Lists).
4. **Faculty** clicks **Assign Recommended EE01 Adaptive Path** (Intervention created in EE07 with `before_co_score = 32%`).

### Workflow 3: Personalized Diagnosis, Adaptive Learning & Closed-Loop Reassessment (EE07 → EE01 → EE07/EE04)
1. **Student** logs in, sees their Learning Dashboard highlighting their active focus area (*"Strengthen CO3 via Linked Lists & Pointers Bridge"*).
2. **EE01** runs a 4-question **Prerequisite Diagnostic** covering Arrays, Pointers, and Linked Lists. It identifies `Pointers` (mastery `0.25`) as the root blocker.
3. **EE01** generates a 3-stage adaptive path (Concept Recap → Scaffolded Exercises → Target Stacks/Queues Practice) and adapts difficulty dynamically as the student answers.
4. Once mastery reaches threshold (`>= 0.70`), **Student** takes the **Adaptive Reassessment** for CO3.
5. **EE01** sends `ReassessmentCompleted` (`after_score = 74%`) to **EE07**, which logs `+42%` improvement, updates the student's Risk Tier from `High` → `Low`, and pushes an anonymized **CQI Action & Outcome Record** to **EE04** for accreditation reporting.

### Workflow 4: HoD Action Plans, IQAC Audit & Next-Cycle Improvement (EE04 + EE07)
1. **HoD** reviews clean standardized department CO/PO attainment reports (replacing manual Excel sheets) and notices `PO3` is below target due to weak `CO3` and `CO4` in `CS301`.
2. **HoD + Course Coordinator** open the **What-If Simulator**, inspect EE07/EE01 remedial closure rates, and draft a formal **CQI Action Plan** (`obe_cqi_action_plans`) to refine COs/teaching plans for the next semester.
3. **IQAC** audits compliance across all departments (verifying approved `1/2/3` mappings, Bloom balance, and CQI evidence) and exports the **Principal / NBA / NAAC Accreditation Dossier**.

---

## 6. System Architecture & Architecture Diagram

We adopt a **Modular Monolith Backend + Unified SPA Frontend + Shared Relational Database** architecture. This enforces strict module boundaries in code while eliminating network hops, duplicate auth, and deployment complexity during the hackathon.

```mermaid
flowchart TB
    subgraph Client["Unified Web Client (React + Vite + Tailwind + Recharts)"]
        UI_Shell["Unified Role-Based Shell (Admin / Faculty / HOD / Student)"]
        UI_EE04["EE04 Views (OBE Setup, Doc Review, Attainment, What-If, Reports)"]
        UI_EE07["EE07 Views (Risk Cohort, Evidence Cards, Interventions, Efficacy)"]
        UI_EE01["EE01 Views (Knowledge Graph, Learning Path, Adaptive Quiz, Progress)"]
        UI_Shell --> UI_EE04
        UI_Shell --> UI_EE07
        UI_Shell --> UI_EE01
    end

    subgraph API_Gateway["FastAPI Application Server (Modular Monolith)"]
        Auth["Core Auth & RBAC Middleware (Supabase JWT + Role Guards)"]
        CoreSvc["Core Academic Registry (Institutions, Users, Courses, Enrollments)"]
        EventBus["In-Process Domain Event Dispatcher"]

        subgraph Mod_EE04["Module 1: EE04 OBE Analytics"]
            EE04_Doc["PDF/CSV Ingestion & Parser"]
            EE04_AI["CO/Mapping/Bloom AI Assistant"]
            EE04_Math["Deterministic Attainment & What-If Engine"]
        end

        subgraph Mod_EE07["Module 2: EE07 Early Warning"]
            EE07_Prof["Student Trend & CO Profiler"]
            EE07_Risk["Explainable Risk Scorer"]
            EE07_Int["Intervention & Efficacy Tracker"]
        end

        subgraph Mod_EE01["Module 3: EE01 Personalized Learning"]
            EE01_KG["NetworkX Concept Dependency Graph"]
            EE01_Diag["Diagnostic & Mastery Tracker"]
            EE01_Gen["Adaptive Path & Quiz Engine"]
        end

        Auth --> CoreSvc
        CoreSvc --> Mod_EE04
        CoreSvc --> Mod_EE07
        CoreSvc --> Mod_EE01
        Mod_EE04 <--> EventBus
        Mod_EE07 <--> EventBus
        Mod_EE01 <--> EventBus
    end

    subgraph External_AI["AI & Document Services"]
        LLM["LLM API (Structured JSON Extraction, Explanations, Quiz Gen)"]
        OCR["PDF/OCR Engine (PyMuPDF / pdfplumber / RapidOCR)"]
    end

    subgraph Data_Layer["Supabase Platform"]
        PG[("PostgreSQL Database (Core + EE04 + EE07 + EE01 Schemas)")]
        SupaAuth["Supabase Auth (JWT / Users)"]
        Storage["Supabase Storage (Syllabi, Question Papers, Reports)"]
    end

    Client -->|"HTTPS REST + Bearer JWT"| Auth
    EE04_Doc --> OCR
    EE04_AI --> LLM
    EE07_Risk --> LLM
    EE01_Gen --> LLM
    API_Gateway --> PG
    Auth --> SupaAuth
    EE04_Doc --> Storage
```

---

## 7. Module Interaction & Data Flow Diagram

```mermaid
sequenceDiagram
    autonumber
    participant Fac as Faculty
    participant EE04 as EE04 (OBE Foundation)
    participant Bus as Internal Event Bus
    participant EE07 as EE07 (Early Warning)
    participant EE01 as EE01 (Adaptive Learning)
    participant Stu as Student

    Fac->>EE04: Upload Syllabus, QPs & Student Marksheets
    EE04->>EE04: AI Extracts COs, Suggests Mappings & Bloom Levels
    Fac->>EE04: Review & Approve Mappings
    EE04->>EE04: Deterministic CO/PO/PSO & Student CO Score Calculation
    EE04->>Bus: Emit AssessmentProcessed(course_id, assessment_id, student_co_scores)
    Bus->>EE07: Trigger Risk & Trend Analysis

    EE07->>EE04: Read Student Marks, CO History & Prereq Links (Read-Only DTO)
    EE07->>EE07: Compute Trends, Concept Errors & Explainable Risk Tiers
    Fac->>EE07: Review Risk Evidence & Assign Remedial Intervention
    EE07->>Bus: Emit InterventionAssigned(student_id, weak_cos, weak_concepts, intervention_id)
    Bus->>EE01: Provision Personalized Learning Plan

    Stu->>EE01: Open Learning Dashboard & Take Prerequisite Diagnostic
    EE01->>EE01: Traverse NetworkX Graph -> Isolate Root Concept Gap
    EE01->>EE01: Generate Personalized Path & Adaptive Exercises
    Stu->>EE01: Complete Exercises & Adaptive Reassessment
    EE01->>Bus: Emit ReassessmentCompleted(student_id, intervention_id, concept_mastery, score_delta)
    Bus->>EE07: Update Intervention Outcome (Before vs After) & Recalculate Risk
    Bus->>EE04: Log Verified CQI Action & Remedial Gain for Accreditation Report
```

---

## 8. Detailed Technology Stack & Justification

| Layer | Selected Technology | Why It Is Required & Trade-off Evaluation |
|---|---|---|
| **Frontend Framework** | **React 18 + TypeScript + Vite** | Fast HMR for 3 parallel frontend developers; TypeScript enforces shared API contract types (`types/contracts.ts`) so integration bugs fail at compile time, not demo time. |
| **Styling & UI** | **Tailwind CSS + Lucide Icons + shadcn/ui patterns** | Rapid consistent styling across all 3 modules without writing custom CSS; clean accessible tables, badges, and drawers. |
| **Data Visualization** | **Recharts + React Flow (or SVG DAG)** | Recharts handles CO/PO bar/radar/line charts cleanly; lightweight SVG/React Flow renders the EE01 Concept Dependency Graph interactively without heavy D3 boilerplate. |
| **Backend Framework** | **Python 3.11+ + FastAPI + Pydantic v2** | Async REST APIs, automatic OpenAPI/Swagger docs (crucial for parallel frontend dev), strict Pydantic schema validation for AI outputs and cross-module contracts. |
| **Database & Auth** | **PostgreSQL (Supabase) + Supabase Auth + Storage** | Single managed Postgres with relational integrity, JSONB for flexible institutional OBE rules/evidence payloads, built-in JWT Auth, and file storage for PDFs. |
| **ORM & Migrations** | **SQLAlchemy 2.0 (async/sync) + Alembic** | Prevents raw SQL drift across 6 developers; Alembic migrations keep schema changes coordinated. |
| **Data & ML Analytics** | **Pandas + NumPy + Scikit-learn** | Pandas/NumPy for deterministic marks aggregation, CO/PO matrix multiplication, and cohort statistics; Scikit-learn for lightweight linear trend slopes & optional risk calibration/clustering—no heavy deep learning needed. |
| **Knowledge Graph** | **NetworkX** | Lightweight in-memory Python DAG loaded from Postgres (`concept_edges`) for shortest-path prerequisite traversal and ancestor queries. Far simpler and more hackathon-safe than Neo4j. |
| **Document Parsing** | **PyMuPDF (`fitz`) + `pdfplumber` + RapidOCR/Tesseract (fallback)** | `pdfplumber` excels at structured tables (syllabi/marksheets); PyMuPDF handles fast text extraction and page rendering; OCR runs *only* if extracted text density indicates a scanned PDF. |
| **LLM Integration** | **Google Gemini API (e.g., `gemini-2.5-flash` / `gemini-2.5-pro` via structured JSON schema)** *(or OpenAI-compatible wrapper)* | Structured JSON mode guarantees valid Pydantic parsing for CO extraction, Bloom tagging, explanations, and adaptive quiz generation. Wrapped behind a single `shared/llm_client.py` with retry, caching, and mock/offline fallback for reliable hackathon demos. |
| **Report Export** | **WeasyPrint / ReportLab (or React Print-to-PDF + JSON/CSV export)** | Clean HTML-to-PDF or programmatic PDF generation for Evidence-Backed Accreditation Reports. |

### Explicitly Rejected Technologies (Avoiding Over-Engineering)
- **No Microservices / Kafka / RabbitMQ:** Unnecessary operational overhead for 6 devs; an in-process async Event Bus + Postgres achieves the same decoupling cleanly.
- **No Neo4j / Graph DB:** Course concept graphs have 15–50 nodes per course; Postgres adjacency table + NetworkX is instant and zero-ops.
- **No Heavy PyTorch / Custom Fine-Tuned LLMs:** Explainable deterministic rules + Scikit-learn + prompt-engineered Structured Outputs beat opaque neural models for academic trust and explainability.

---

## 9. Database Schema, Entities, Relationships & ER Diagram

### Schema Ownership Rules
- **`core_*` tables:** Owned by **Shared Core** (seeded/managed by Admin; read by all modules).
- **`obe_*` tables:** Owned by **EE04**. EE07/EE01 read via views/service DTOs; EE01/EE07 only append to `obe_cqi_logs` via contract.
- **`ews_*` tables:** Owned by **EE07**. Reads `core_*` and `obe_*`; writes risk assessments and interventions.
- **`lrn_*` tables:** Owned by **EE01**. Reads `core_*`, `obe_course_outcomes`, `ews_interventions`; writes concept graphs, mastery states, learning paths, and quiz attempts.

### Entity Relationship Diagram (Mermaid)

```mermaid
erDiagram
    core_institutions ||--o{ core_departments : has
    core_departments ||--o{ core_programs : offers
    core_departments ||--o{ core_users : employs_or_enrolls
    core_programs ||--o{ core_program_outcomes : defines
    core_programs ||--o{ core_courses : contains
    core_courses ||--o{ core_course_instructors : assigns
    core_users ||--o{ core_course_instructors : teaches_or_coordinates
    core_courses ||--o{ core_enrollments : enrolls
    core_users ||--o{ core_enrollments : student_in

    core_institutions ||--o{ obe_attainment_configs : configures
    core_courses ||--o{ obe_course_outcomes : defines
    core_courses ||--o{ obe_lesson_plans : plans_teaching
    obe_course_outcomes ||--o{ obe_lesson_plans : aligned_to
    core_courses ||--o{ obe_documents : stores
    core_courses ||--o{ obe_assessments : conducts
    obe_course_outcomes ||--o{ obe_co_po_mappings : maps_to
    core_program_outcomes ||--o{ obe_co_po_mappings : mapped_by
    obe_assessments ||--o{ obe_questions : contains
    obe_questions ||--o{ obe_question_co_mappings : tagged_with
    obe_course_outcomes ||--o{ obe_question_co_mappings : tested_by
    obe_questions ||--o{ obe_student_question_marks : scored_in
    core_users ||--o{ obe_student_question_marks : earns
    core_courses ||--o{ obe_attainment_snapshots : records
    core_courses ||--o{ obe_cqi_logs : logs_cqi
    core_courses ||--o{ obe_cqi_action_plans : plans_cqi

    core_institutions ||--o{ ews_risk_configs : configures_risk
    core_users ||--o{ ews_student_risk_profiles : evaluated_in
    core_courses ||--o{ ews_student_risk_profiles : scoped_to
    ews_student_risk_profiles ||--o{ ews_interventions : triggers
    core_users ||--o{ ews_interventions : assigned_by
    ews_interventions ||--o{ ews_intervention_outcomes : measures

    core_courses ||--o{ lrn_concepts : decomposes_into
    lrn_concepts ||--o{ lrn_concept_edges : prerequisite_of
    lrn_concepts ||--o{ lrn_concept_co_map : linked_to
    obe_course_outcomes ||--o{ lrn_concept_co_map : covered_by
    core_users ||--o{ lrn_student_mastery : tracks
    lrn_concepts ||--o{ lrn_student_mastery : mastered_by
    core_users ||--o{ lrn_learning_paths : follows
    ews_interventions ||--o| lrn_learning_paths : initiates
    lrn_learning_paths ||--o{ lrn_path_steps : contains
    lrn_learning_paths ||--o{ lrn_quiz_attempts : assesses
```

### Detailed Table Specifications

#### A. Shared Core Tables (`core_*`)
| Table | Key Columns | Purpose |
|---|---|---|
| `core_institutions` | `id (UUID PK)`, `name`, `code`, `accreditation_body (NBA/ABET)` | Multi-tenant root entity. |
| `core_departments` | `id (PK)`, `institution_id (FK)`, `name`, `code` | Academic department (e.g., CSE). |
| `core_programs` | `id (PK)`, `department_id (FK)`, `name`, `degree_type` | e.g., B.Tech Computer Engineering. |
| `core_users` | `id (UUID PK = Supabase Auth UID)`, `email`, `full_name`, `role (ADMIN/FACULTY/HOD/IQAC/STUDENT)`, `department_id (FK)`, `roll_number (nullable)` | Unified identity and RBAC base role. |
| `core_courses` | `id (PK)`, `program_id (FK)`, `code`, `title`, `semester`, `academic_year`, `coordinator_id (FK)`, `prerequisite_course_ids (JSONB)` | Course catalog & Course Coordinator ownership. |
| `core_course_instructors` | `id (PK)`, `course_id (FK)`, `faculty_id (FK)`, `section_name (A/B/C)`, `is_coordinator (bool)` | Separates Course Coordinator from section Faculty. |
| `core_enrollments` | `id (PK)`, `course_id (FK)`, `student_id (FK)`, `status (ACTIVE/COMPLETED)` | Links students to courses. |
| `core_program_outcomes` | `id (PK)`, `program_id (FK)`, `code (PO1..PO12 / PSO1..PSO2)`, `type (PO/PSO)`, `title`, `description` | Official PO & PSO definitions. |

#### B. EE04 Tables (`obe_*`)
| Table | Key Columns | Purpose |
|---|---|---|
| `obe_attainment_configs` | `id (PK)`, `institution_id (FK)`, `direct_weight (0.8)`, `indirect_weight (0.2)`, `student_target_pct (60.0)`, `level_thresholds_json`, `po_formula_type` | Flexible institutional OBE calculation rules. |
| `obe_course_outcomes` | `id (PK)`, `course_id (FK)`, `co_code (CO1..CO5)`, `statement`, `bloom_target_level`, `quality_score`, `quality_feedback (JSONB)`, `status (AI_SUGGESTED/APPROVED)` | Course Outcomes with AI quality diagnostics. |
| `obe_co_po_mappings` | `id (PK)`, `co_id (FK)`, `po_id (FK)`, `correlation_level (0..3)`, `ai_suggested_level`, `ai_rationale`, `approval_status (AI_SUGGESTED/APPROVED/MODIFIED)`, `approved_by (FK)` | Auditable CO–PO–PSO matrix. |
| `obe_documents` | `id (PK)`, `course_id (FK)`, `doc_type (SYLLABUS/QUESTION_PAPER/MARKSHEET/SURVEY)`, `file_url`, `parse_status`, `extracted_payload (JSONB)` | Source documents & raw extraction provenance. |
| `obe_assessments` | `id (PK)`, `course_id (FK)`, `name (CIA1/CIA2/ENDSEM/SURVEY)`, `assessment_type (DIRECT/INDIRECT)`, `max_marks`, `weightage`, `conducted_date` | Assessment events. |
| `obe_questions` | `id (PK)`, `assessment_id (FK)`, `q_number (1a, 1b)`, `text`, `max_marks`, `ai_bloom_level`, `approved_bloom_level`, `concept_tags (JSONB)` | Extracted questions with Bloom levels. |
| `obe_question_co_mappings` | `id (PK)`, `question_id (FK)`, `co_id (FK)`, `weight (float, default 1.0)`, `ai_confidence`, `ai_rationale`, `approval_status` | Question-to-CO links. |
| `obe_student_question_marks` | `id (PK)`, `question_id (FK)`, `student_id (FK)`, `marks_obtained`, `is_absent (bool)` | Granular observed student scores. |
| `obe_student_co_scores` | `id (PK)`, `student_id (FK)`, `course_id (FK)`, `assessment_id (FK, nullable for aggregate)`, `co_id (FK)`, `score_pct`, `max_possible`, `obtained_marks`, `computed_at` | Deterministic per-student CO attainment cache. |
| `obe_attainment_snapshots` | `id (PK)`, `course_id (FK)`, `config_id (FK)`, `co_attainment_json`, `po_attainment_json`, `weak_cos_json`, `coverage_gaps_json`, `is_official (bool)`, `created_at` | Immutable calculation snapshots for historical tracking & reports. |
| `obe_cqi_logs` | `id (PK)`, `course_id (FK)`, `co_id (FK)`, `source_module (EE07/EE01)`, `action_summary`, `participants_count`, `avg_pre_score`, `avg_post_score`, `created_at` | Closed-loop CQI telemetry for accreditation. |
| `obe_lesson_plans` | `id (PK)`, `course_id (FK)`, `co_id (FK)`, `faculty_id (FK)`, `lecture_no`, `topic`, `materials_json`, `delivery_status` | Faculty CO-aligned lesson plans & materials (reusable by EE01). |
| `obe_cqi_action_plans` | `id (PK)`, `course_id (FK)`, `co_id (FK)`, `drafted_by_hod_id (FK)`, `coordinator_id (FK)`, `weakness_summary`, `planned_actions`, `target_semester`, `iqac_audit_status (DRAFT/SUBMITTED/VERIFIED)` | HoD + Course Coordinator CQI plans audited by IQAC. |

#### C. EE07 Tables (`ews_*`)
| Table | Key Columns | Purpose |
|---|---|---|
| `ews_risk_configs` | `id (PK)`, `institution_id (FK)`, `low_max (35)`, `medium_max (65)`, `signal_weights_json`, `min_assessments_for_high (2)` | Transparent configurable risk thresholds & weights. |
| `ews_student_risk_profiles` | `id (PK)`, `student_id (FK)`, `course_id (FK)`, `risk_tier (LOW/MEDIUM/HIGH/INSUFFICIENT_DATA)`, `risk_score (0..100)`, `confidence (0..1)`, `weak_co_ids (JSONB)`, `weak_concept_ids (JSONB)`, `evidence_factors (JSONB)`, `assumptions (JSONB)`, `evaluated_at` | Explainable, multi-signal student risk state. |
| `ews_risk_history` | `id (PK)`, `student_id (FK)`, `course_id (FK)`, `assessment_id (FK)`, `risk_tier`, `risk_score`, `snapshot_date` | Longitudinal risk trajectory. |
| `ews_interventions` | `id (PK)`, `risk_profile_id (FK)`, `student_id (FK)`, `course_id (FK)`, `assigned_by (FK)`, `intervention_type (EE01_PATH/OFFICE_HOURS/PEER_GROUP/PREREQ_BRIDGE)`, `target_co_ids (JSONB)`, `target_concept_ids (JSONB)`, `recommended_rationale`, `sessions_log (JSONB)`, `status (RECOMMENDED/ASSIGNED/IN_PROGRESS/COMPLETED/ESCALATED)`, `before_score_pct`, `due_date`, `created_at` | Remedial tracking + offline session attendance/notes. |
| `ews_intervention_outcomes` | `id (PK)`, `intervention_id (FK)`, `reassessment_source (EE01/EE04)`, `before_score_pct`, `after_score_pct`, `delta_pct`, `risk_tier_before`, `risk_tier_after`, `efficacy_label (IMPROVED/PARTIAL/NO_CHANGE)`, `recorded_at` | Before-and-after impact verification. |

#### D. EE01 Tables (`lrn_*`)
| Table | Key Columns | Purpose |
|---|---|---|
| `lrn_concepts` | `id (PK)`, `course_id (FK)`, `name`, `slug`, `description`, `difficulty_base (1..3)`, `learning_resources (JSONB)` | Granular domain concepts. |
| `lrn_concept_edges` | `id (PK)`, `course_id (FK)`, `prerequisite_concept_id (FK)`, `dependent_concept_id (FK)`, `strength (1..3)` | Directed edges for NetworkX DAG. |
| `lrn_concept_co_map` | `id (PK)`, `concept_id (FK)`, `co_id (FK)`, `relevance_weight` | Connects curriculum COs to concepts. |
| `lrn_student_mastery` | `id (PK)`, `student_id (FK)`, `concept_id (FK)`, `mastery_score (0.0..1.0)`, `provenance (OBSERVED_EXAM/OBSERVED_QUIZ/INFERRED_GAP)`, `attempts_count`, `consecutive_failures`, `persistent_difficulty (bool)`, `updated_at` | Dynamic learner profile. |
| `lrn_learning_paths` | `id (PK)`, `student_id (FK)`, `course_id (FK)`, `intervention_id (FK, nullable)`, `target_co_id (FK)`, `diagnosed_root_concept_id (FK, nullable)`, `explanation`, `status (DIAGNOSING/ACTIVE/READY_FOR_REASSESSMENT/COMPLETED)`, `created_at` | Personalized pathway record. |
| `lrn_path_steps` | `id (PK)`, `path_id (FK)`, `step_order`, `concept_id (FK)`, `step_type (DIAGNOSTIC/CONCEPT_REVIEW/ADAPTIVE_PRACTICE/REASSESSMENT)`, `target_difficulty (EASY/MEDIUM/HARD)`, `status (LOCKED/ACTIVE/DONE)`, `resources_json` | Ordered steps in path. |
| `lrn_quiz_attempts` | `id (PK)`, `path_id (FK)`, `step_id (FK)`, `student_id (FK)`, `concept_id (FK)`, `attempt_mode (DIAGNOSTIC/ADAPTIVE/REASSESSMENT)`, `questions_json`, `answers_json`, `score_pct`, `difficulty_progression (JSONB)`, `completed_at` | Adaptive quiz telemetry & reassessment output. |

---

## 10. API Architecture & Proposed Endpoint List

**Conventions:**
- Base prefix: `/api/v1`
- Auth: `Authorization: Bearer <supabase_jwt>`
- Envelope: Standard JSON responses with Pydantic validation and consistent error objects (`{ "error": { "code": "...", "message": "...", "details": ... } }`).

### 10.1 Shared Core Endpoints (`/api/v1/core`)
| Method | Endpoint | Roles | Purpose |
|---|---|---|---|
| `GET` | `/core/me` | All | Current user profile, role, department, and course scope. |
| `POST/GET` | `/core/institutions`, `/core/departments`, `/core/programs` | Admin, HOD | Academic hierarchy CRUD. |
| `POST/GET` | `/core/courses` | Admin, C. Coord., Faculty, HoD, IQAC | Create/list courses; `GET /core/courses/{id}` returns overview. |
| `POST/GET` | `/core/courses/{id}/instructors` | Admin, C. Coord., HoD | Assign Course Coordinator and section Faculty (`A/B/C`). |
| `POST` | `/core/courses/{id}/enrollments/bulk` | Admin, Faculty | Enroll students via CSV/JSON. |
| `GET` | `/core/courses/{id}/students` | Admin, Faculty, HOD | List enrolled students (privacy-filtered). |

### 10.2 EE04 Endpoints (`/api/v1/obe`)
| Method | Endpoint | Roles | Purpose |
|---|---|---|---|
| `GET/PUT` | `/obe/configs/{institution_id}` | Admin, IQAC, HoD | Configure attainment thresholds, direct/indirect weights, `0/1/2/3` PO scaling. |
| `POST` | `/obe/courses/{course_id}/documents/upload` | C. Coord., Faculty | Upload syllabus, question paper, or marksheet file. |
| `POST` | `/obe/documents/{doc_id}/extract-cos` | C. Coord. | AI-assisted CO extraction + CO quality lint from syllabus. |
| `POST/PUT` | `/obe/courses/{course_id}/cos` | C. Coord. | Save/lock official COs (`status=APPROVED`). |
| `POST` | `/obe/courses/{course_id}/mappings/suggest` | C. Coord. | AI-assisted `1/2/3` CO–PO–PSO matrix generation with rationales. |
| `PUT` | `/obe/courses/{course_id}/mappings/approve` | C. Coord. | Bulk edit & lock `0/1/2/3` CO–PO–PSO matrix. |
| `POST/GET` | `/obe/courses/{course_id}/lesson-plans` | Faculty, C. Coord. | Create/list CO-aligned lesson plans & teaching materials. |
| `POST` | `/obe/assessments/{assessment_id}/parse-paper` | Faculty, C. Coord. | Extract questions/subquestions, suggest CO + Bloom + concept tags. |
| `PUT` | `/obe/assessments/{assessment_id}/questions/approve` | Faculty, C. Coord. | Approve/edit Question–CO–Bloom mappings + get coverage audit. |
| `POST` | `/obe/assessments/{assessment_id}/marks/upload` | Faculty, C. Coord. | Ingest section CSV/XLSX/ERP marksheet; Coordinator aggregation triggers `AssessmentProcessed`. |
| `POST` | `/obe/courses/{course_id}/indirect-survey` | C. Coord., Faculty | Submit indirect CO exit survey ratings. |
| `GET` | `/obe/courses/{course_id}/attainment` | C. Coord., Faculty, HoD, IQAC | Deterministic CO, weighted PO, PSO attainment, weak COs, coverage gaps. |
| `POST` | `/obe/courses/{course_id}/what-if` | C. Coord., HoD, IQAC | Run non-persistent What-If CO→PO/PSO simulation. |
| `GET` | `/obe/departments/{dept_id}/analytics` | HoD, IQAC, Admin | Clean cross-course PO/PSO heatmaps & semester trends. |
| `POST/GET` | `/obe/courses/{course_id}/cqi-action-plans` | HoD, C. Coord., IQAC | Draft/review CQI action plans for next semester cycle. |
| `GET` | `/obe/iqac/audit` | IQAC, Admin | Cross-department compliance audit (locked mappings, surveys, CQI closure). |
| `POST` | `/obe/iqac/reports/accreditation` | IQAC, HoD, C. Coord. | Generate Principal / NBA / NAAC evidence-backed accreditation dossier (PDF/JSON). |

### 10.3 EE07 Endpoints (`/api/v1/ews`)
| Method | Endpoint | Roles | Purpose |
|---|---|---|---|
| `GET/PUT` | `/ews/configs/{institution_id}` | Admin, IQAC, HoD | Configure Low/Med/High risk thresholds and signal weights. |
| `POST` | `/ews/courses/{course_id}/evaluate` | Faculty, C. Coord., System | Run/refresh cohort risk evaluation (also auto-triggered by EE04). |
| `GET` | `/ews/courses/{course_id}/dashboard` | Faculty, C. Coord., HoD | Cohort risk summary, distribution, weak CO/concept clusters. |
| `GET` | `/ews/courses/{course_id}/students` | Faculty, C. Coord., HoD | Filterable student risk list with tier, score, trend, top factor. |
| `GET` | `/ews/students/{student_id}/courses/{course_id}/profile` | Faculty, C. Coord., HoD, Student (self) | Full explainable risk profile, CO trajectory, prerequisite alerts, assumptions. |
| `GET` | `/ews/students/{student_id}/trajectory` | Faculty, HoD, Student (self) | Longitudinal cross-semester performance & risk history. |
| `POST` | `/ews/interventions` | Faculty, C. Coord. | Assign intervention (optionally triggers EE01 learning path creation). |
| `POST` | `/ews/interventions/{id}/sessions` | Faculty | Log offline remedial session attendance, date & advisor notes. |
| `PATCH` | `/ews/interventions/{id}` | Faculty, C. Coord. | Update intervention notes/status. |
| `GET` | `/ews/courses/{course_id}/interventions` | Faculty, C. Coord., HoD | List interventions and before/after efficacy metrics. |
| `GET` | `/ews/departments/{dept_id}/efficacy` | HoD, IQAC, Admin | Department-wide intervention ROI & risk reduction metrics. |

### 10.4 EE01 Endpoints (`/api/v1/learning`)
| Method | Endpoint | Roles | Purpose |
|---|---|---|---|
| `POST` | `/learning/courses/{course_id}/graph/generate` | Faculty | AI-assisted concept DAG extraction from EE04 syllabus + CO links. |
| `GET/PUT` | `/learning/courses/{course_id}/graph` | Faculty, Student (GET) | Retrieve/edit Concept Dependency Graph (nodes + prerequisite edges + CO links). |
| `GET` | `/learning/students/me/dashboard` | Student | Personal mastery radar, active paths, weak concepts, progress trend. |
| `GET` | `/learning/students/{student_id}/mastery` | Student (self), Faculty | Concept-level mastery breakdown with provenance labels. |
| `POST` | `/learning/paths/generate` | Student, Faculty, System | Generate/diagnose personalized learning path from weak CO/intervention. |
| `GET` | `/learning/paths/{path_id}` | Student (self), Faculty | Fetch full path steps, diagnosed root gap, and explanation. |
| `POST` | `/learning/paths/{path_id}/steps/{step_id}/quiz/start` | Student | Generate/load diagnostic, adaptive practice, or reassessment quiz. |
| `POST` | `/learning/quizzes/{attempt_id}/submit` | Student | Submit answers, adapt difficulty, update mastery; triggers `ReassessmentCompleted` if reassessment. |
| `GET` | `/learning/courses/{course_id}/persistent-difficulties` | Faculty | Surface students flagged with `persistent_difficulty = true`. |

---

## 11. Shared Data Contracts Between EE04, EE07, and EE01

All inter-module data exchange uses versioned Pydantic schemas in `backend/app/shared/contracts.py` and mirrored TypeScript interfaces in `frontend/src/shared/types/contracts.ts`.

### Contract 1: `AssessmentProcessedEvent` (EE04 → EE07 & EE01)
*Emitted when EE04 completes deterministic marks processing for an assessment.*
```json
{
  "event_type": "AssessmentProcessed",
  "version": "1.0",
  "course_id": "uuid",
  "assessment_id": "uuid",
  "assessment_name": "CIA-2",
  "conducted_at": "2026-10-15T10:00:00Z",
  "weak_course_cos": [
    { "co_id": "uuid", "co_code": "CO3", "class_attainment_level": 1.2, "target_level": 2.0 }
  ],
  "student_co_scores": [
    {
      "student_id": "uuid",
      "co_id": "uuid",
      "co_code": "CO3",
      "obtained_marks": 6.5,
      "max_marks": 20.0,
      "score_pct": 32.5,
      "bloom_breakdown": { "Understand": 50.0, "Apply": 20.0 },
      "concept_tags": ["stacks", "queues", "linked-lists"]
    }
  ]
}
```

### Contract 2: `StudentRiskProfileDTO` & `InterventionAssignedEvent` (EE07 → EE01)
*Emitted when Faculty assigns an EE01 remedial intervention (or queried by EE01 when a student initiates self-remediation).*
```json
{
  "event_type": "InterventionAssigned",
  "version": "1.0",
  "intervention_id": "uuid",
  "student_id": "uuid",
  "course_id": "uuid",
  "risk_context": {
    "risk_tier": "HIGH",
    "risk_score": 76.4,
    "confidence": 0.85,
    "evidence_summary": [
      "CO3 score dropped from 48% (CIA1) to 32.5% (CIA2)",
      "0/2 Apply-level questions answered correctly on Stacks/Queues"
    ]
  },
  "target_co_ids": ["uuid-co3"],
  "suspected_weak_concepts": ["stacks", "linked-lists"],
  "baseline_score_pct": 32.5
}
```

### Contract 3: `ReassessmentCompletedEvent` & `MasteryUpdateDTO` (EE01 → EE07 & EE04)
*Emitted when a student finishes an EE01 adaptive reassessment (or triggers persistent-difficulty escalation).*
```json
{
  "event_type": "ReassessmentCompleted",
  "version": "1.0",
  "intervention_id": "uuid",
  "student_id": "uuid",
  "course_id": "uuid",
  "target_co_id": "uuid-co3",
  "diagnosed_root_concept": {
    "concept_id": "uuid",
    "name": "Pointers & Memory References",
    "initial_mastery": 0.25,
    "post_mastery": 0.80
  },
  "reassessment_score_pct": 74.0,
  "baseline_score_pct": 32.5,
  "improvement_delta_pct": 41.5,
  "persistent_difficulty_flagged": false,
  "completed_at": "2026-10-28T16:30:00Z"
}
```

### Synchronization & Data Ownership Guarantees
1. **No Direct Cross-Module Writes:** EE07 never writes to `obe_student_co_scores`; EE01 never mutates `ews_interventions`. Cross-module mutations happen exclusively via the internal Event Bus handlers (`on_assessment_processed`, `on_intervention_assigned`, `on_reassessment_completed`).
2. **Official vs. Remedial Integrity:** EE01 reassessment results update `ews_intervention_outcomes` and append to `obe_cqi_logs`. They **never** silently alter official university exam marks in `obe_student_question_marks`.

---

## 12. AI/ML Architecture & Approach per Module

### Global AI Guardrails
- **Human-in-the-Loop:** All EE04 LLM outputs carry `approval_status = AI_SUGGESTED`. Official attainment math ignores unapproved records.
- **Deterministic Numerical Isolation:** The LLM is never asked to compute averages, percentages, attainment levels, or risk totals.
- **Structured Outputs & Caching:** Every LLM call uses Pydantic JSON schema enforcement and hashes the input (`sha256`) into a cache table/directory so repeated demo runs are fast, deterministic, and immune to API hiccups.

### 12.1 EE04 AI Pipeline (Document & Mapping Intelligence)
- **PDF/Table Extraction:** `pdfplumber` extracts structured syllabus tables & marksheets; `PyMuPDF` extracts text from question papers; OCR fallback activates only if extracted character count per page < 50.
- **CO Quality Linter:** Hybrid rule + LLM check against Bloom's action verb taxonomy (flags vague verbs like *"understand"* or *"know"* and suggests measurable alternatives like *"implement"* or *"analyze"*).
- **CO–PO–PSO & Question–CO Mapper:** Zero-shot/few-shot LLM prompt receiving PO1–PO12 descriptors + CO statements + Question text. Returns `{level: 0..3, bloom_level, concepts[], confidence, rationale}`.

### 12.2 EE07 AI/ML Pipeline (Explainable Risk & Trend Analytics)
- **Feature Engineering (Pandas/NumPy):**
  1. `latest_co_avg`: Mean CO score across latest assessment.
  2. `co_trend_slope`: Linear slope across assessment timestamps (`numpy.polyfit` when `>= 2` assessments exist).
  3. `weak_co_ratio`: Fraction of course COs below institutional threshold (`< 60%`).
  4. `higher_bloom_accuracy`: Accuracy on `Apply/Analyze/Evaluate` questions vs. `Remember/Understand`.
  5. `persistent_concept_errors`: Recurrence count of low scores across shared concept tags.
- **Transparent Scoring Model:**
  - Configurable weighted risk formula (`0–100`) mapped to `LOW (<35)`, `MEDIUM (35–65)`, `HIGH (>65)`—with optional Scikit-learn Logistic Regression / Decision Tree calibration trained on synthetic cohort data to validate weight sensitivity.
  - **Cold-Start Guardrail:** If `< 2` assessments exist, caps label at `EARLY_WATCH` / `MEDIUM` maximum and explicitly states `"Based on 1 assessment; awaiting second checkpoint"` in `assumptions`.
  - **Explainability:** Each feature outputs its exact point contribution (additive decomposition) + an LLM-summarized plain-English advisor brief citing only observed numbers.

### 12.3 EE01 AI/ML Pipeline (Knowledge Graph & Adaptive Engine)
- **Knowledge Graph (NetworkX):** Directed Acyclic Graph (`nx.DiGraph`) stored in Postgres. Supports `ancestors(G, target_concept)` to discover all prerequisite dependencies.
- **Mastery Model (BKT-Lite / Exponentially Weighted Mastery):**
  - Initialized from EE04 question-level concept tags (`mastery = score_pct / 100`, `provenance = OBSERVED_EXAM`) or `0.5 (unknown)` for untested prerequisites.
  - Updated after every EE01 response: `M_new = M_old + alpha * (correct - M_old)` adjusted by question difficulty weight (`Easy: 0.2`, `Medium: 0.3`, `Hard: 0.4`).
- **Diagnostic & Adaptive Loop:**
  1. Traverse upstream prerequisites with mastery `< 0.6` or `unknown`.
  2. Serve 1–2 diagnostic items per suspected prerequisite to locate the deepest failing node (Root Gap).
  3. Generate/select exercises at difficulty matched to current mastery (`<0.4 → EASY`, `0.4–0.7 → MEDIUM`, `>0.7 → HARD`), stepping up after 2 consecutive wins and down after 2 misses.
  4. Trigger `persistent_difficulty` alert if mastery remains `< 0.5` after 3 practice cycles.

---

## 13. Role-Based Access & Permission Design

| Capability / Resource | Admin | C. Coord. | Faculty | HoD | IQAC | Student |
|---|---|---|---|---|---|---|
| Institution, Dept, User, OBE/Risk Config | Full CRUD | Read Config | Read Config | Read + Dept Analytics | Read + Audit Standards | None |
| Course Creation, Coordinator & Enrollment | Full CRUD | Manage Own Course | View Assigned Section | Read Dept Courses | Read All Depts | Read Enrolled |
| Set & Lock COs + `1/2/3` CO–PO–PSO Matrix | Read | **Full (Own Course)** | Read Locked COs | Read + Audit | Audit Compliance | None |
| Lesson Plans, QPs & Section Marks Upload | Read | Own Course + Aggregate | **Full (Own Section)** | Read | Audit | None |
| View Student Marks & Risk (EE07) | Metadata Only | Course Cohort | Own Section Students | Dept Aggregate + Escalations | Anonymized Stats Only | **Own Profile Only** |
| Assign Interventions & Remedial Sessions | None | Full (Own Course) | Full (Own Section) | View Efficacy | View Aggregate CQI | View Own Assigned |
| Concept Graph Editing (EE01) | None | Edit (Own Course) | Suggest / View | Read | Read | Read Only |
| Adaptive Paths, Quizzes, Reassessment (EE01) | None | View Course Progress | View Section Progress | View Aggregate CQI | Verify CQI Closure | **Full (Own Learning)** |
| CQI Action Plans & Principal/NBA Reports | Export | Draft Action Plans | Input Feedback | **Draft Dept Action Plans** | **Final Institutional Dossier** | None |

**Privacy & Security Controls:**
- **FastAPI RBAC Dependencies:** `require_role([Role.FACULTY, Role.HOD])` + course-ownership verification (`verify_faculty_owns_course`) on every route.
- **Student Data Isolation:** Students query `/me/*` or `/students/{id}` strictly guarded by `current_user.id == student_id`. Student names are omitted from department-level accreditation exports.
- **No Unconsented Failure Labels:** UI uses supportive framing (*"Support Recommended"*, *"Focus Area"*, *"Needs Reinforcement"*) rather than punitive tags.

---

## 14. Frontend Page & Component Breakdown

### Shared Shell & Common Components (`frontend/src/shared/`)
- `AppShell.tsx` (Role-aware sidebar navigation, course/semester switcher, notification bell for interventions/escalations)
- `AuthPage.tsx` (Supabase Auth login + quick role-demo switcher for hackathon judges)
- `ProvenanceBadge.tsx` (Visual pill distinguishing `Observed`, `AI Suggested`, `Predicted/Estimated`)
- `DataTable.tsx`, `MetricCard.tsx`, `FileDropzone.tsx`, `ConfirmApprovalModal.tsx`

### Module 1: EE04 Pages (`frontend/src/modules/ee04/`)
1. `AdminSetupPage.tsx` — Institution, departments, users, and **Attainment & Risk Rule Configurators** (Admin).
2. `CourseOBESetupPage.tsx` — Syllabus upload, AI CO Extraction & Quality Linter, interactive **`0/1/2/3` CO–PO–PSO Approval Matrix** (Course Coordinator) + **CO Lesson Plan & Material Manager** (Faculty).
3. `AssessmentIntelligencePage.tsx` — Question Paper PDF upload, split-pane **Question Extraction & Bloom/CO Review**, Coverage Gap Alert Banner, Section Marksheet CSV/ERP upload.
4. `AttainmentDashboardPage.tsx` — Recharts CO bar charts, weighted PO/PSO radar/bar charts, Weak CO highlights, historical multi-semester trend line, **What-If Simulator** drawer.
5. `HODOverviewPage.tsx` — Clean department-wide cross-course PO/PSO heatmap & **CQI Action Plan Drafter** (HoD + Course Coordinator).
6. `IQACAuditPage.tsx` — Institution-wide compliance checklist, CQI closure verification, and **Principal / NBA / NAAC Accreditation Dossier Export** (IQAC).

### Module 2: EE07 Pages (`frontend/src/modules/ee07/`)
1. `EarlyWarningDashboardPage.tsx` — Cohort Risk KPIs (High/Med/Low), Risk Distribution Pie/Bar (Recharts), CO-wise Struggle Heatmap, searchable/filterable Student Risk Table.
2. `StudentRiskDetailDrawer.tsx` (or Page) — **Explainable Risk Evidence Card** (contributing factors + observed data + assumptions), Multi-assessment CO Trend Chart, Prerequisite Gap Alert, **"Assign EE01 Remedial Path"** action modal.
3. `InterventionTrackerPage.tsx` — Kanban/table of active interventions, before-vs-after dumbbell/grouped bar chart comparing pre-intervention vs. post-reassessment scores.

### Module 3: EE01 Pages (`frontend/src/modules/ee01/`)
1. `StudentLearningDashboardPage.tsx` — Student home: active learning recommendations with *"Why this was recommended"*, concept mastery progress bars, assigned remedial badge, recent score growth.
2. `ConceptKnowledgeGraphPage.tsx` — Interactive visual DAG of course concepts color-coded by mastery (`Red < 0.4`, `Amber 0.4–0.7`, `Green > 0.7`), highlighting diagnosed root gap; editable by Faculty.
3. `AdaptiveLearningWorkspacePage.tsx` — Step-by-step personalized path player: Concept Explainer Card → Worked Example → **Adaptive Quiz Engine** (live difficulty indicator badge, hints on error, immediate feedback) → **Reassessment Mode**.

---

## 15. Backend Service Breakdown

```text
backend/
├── app/
│   ├── main.py                     # FastAPI app factory, CORS, exception handlers, router registration
│   ├── core/
│   │   ├── config.py               # Env vars (Supabase, LLM API, OCR toggle)
│   │   ├── database.py             # SQLAlchemy engine & session dependency
│   │   ├── security.py             # Supabase JWT verification & RBAC dependencies
│   │   ├── event_bus.py            # Lightweight async in-process pub/sub dispatcher
│   │   └── models.py & router.py   # Core academic registry (Institutions, Users, Courses, POs)
│   ├── shared/
│   │   ├── contracts.py            # Cross-module Pydantic DTOs & Event schemas
│   │   ├── llm_client.py           # Unified structured-output LLM wrapper + response cache
│   │   └── pdf_parser.py           # PyMuPDF + pdfplumber + OCR fallback utility
│   └── modules/
│       ├── ee04_obe/
│       │   ├── models.py, schemas.py, router.py
│       │   ├── ai_extractor.py     # CO extraction, CO quality, CO-PO & QP mapping suggestions
│       │   ├── attainment_engine.py# Deterministic CO/PO/PSO math & What-If simulator
│       │   └── report_builder.py   # Evidence-backed accreditation report generator
│       ├── ee07_ews/
│       │   ├── models.py, schemas.py, router.py
│       │   ├── profiler_service.py # Consumes EE04 DTOs, computes trends & concept error clusters
│       │   ├── risk_engine.py      # Transparent weighted scorer + explainability breakdown
│       │   └── intervention_svc.py # Lifecycle, EE01 dispatch, before/after efficacy math
│       └── ee01_learning/
│           ├── models.py, schemas.py, router.py
│           ├── graph_service.py    # NetworkX DAG loader, ancestor/root-gap traversal
│           ├── mastery_engine.py   # Dynamic concept mastery & persistent difficulty detector
│           └── adaptive_engine.py  # Path generator, adaptive quiz generator, reassessment scorer
```

---

## 16. Team-Wise Task Distribution (All 6 Members)

### Pre-Parallel Shared Setup (Hours 0–4, All Leads / Cross-Pair)
Before splitting, 1 backend-oriented member + 1 frontend-oriented member bootstrap the shared repo skeleton (`database.py`, `security.py`, `contracts.py`, `AppShell.tsx`, `AuthPage.tsx`, Supabase project, and seed script) while the remaining 4 define detailed prompts, test CSVs, and UI wireframes.

| Team | Member | Primary Role | Core Ownership |
|---|---|---|---|
| **Team 1 (EE04)** | **Member 1 (M1)** | Backend & OBE Math/AI Lead | Shared Core bootstrap (`core/*`, `llm_client.py`, `pdf_parser.py`), EE04 DB models, AI extraction/mapping services, Deterministic Attainment & What-If Engine, `AssessmentProcessed` emitter, Accreditation Report generator. |
| **Team 1 (EE04)** | **Member 2 (M2)** | Frontend & OBE UX Lead | Shared `AppShell` + Auth + `ProvenanceBadge`, EE04 pages (Admin Config, CO–PO Approval Matrix, QP Review Split-Pane, Attainment Charts, What-If Simulator, HOD Heatmap). |
| **Team 2 (EE07)** | **Member 3 (M3)** | Backend & Risk Analytics Lead | EE07 DB models, `AssessmentProcessed` listener, Trend & Concept Profiler (Pandas/NumPy), Explainable Risk Scorer, Intervention & Efficacy API, `InterventionAssigned` emitter. |
| **Team 2 (EE07)** | **Member 4 (M4)** | Frontend & Success Dashboard Lead | EE07 Risk Cohort Dashboard, Student Explainable Evidence Drawer, CO Trajectory Charts, Intervention Assignment Modal, Before-vs-After Efficacy Visualizations. |
| **Team 3 (EE01)** | **Member 5 (M5)** | Backend & Knowledge Graph/Adaptive Lead | EE01 DB models, NetworkX Concept DAG service, Diagnostic & Mastery Engine, AI Adaptive Quiz/Path Generator, `ReassessmentCompleted` emitter, Persistent Difficulty flagger. |
| **Team 3 (EE01)** | **Member 6 (M6)** | Frontend & Learning Experience Lead | Student Learning Dashboard, Interactive Concept Knowledge Graph Viewer (color-coded mastery + root gap), Personalized Path Player, Adaptive Quiz & Reassessment UI. |

---

## 17. Individual Ownership Within Each Pair (Avoiding Merge Conflicts)

- **Strict Vertical Separation:** Within each pair, one member owns `backend/app/modules/<eeXX>/` + API tests, and the other owns `frontend/src/modules/<eeXX>/` + Recharts/UI components. Neither member edits another team's module directory.
- **Shared File Governance:**
  - `shared/contracts.py` & `frontend/src/shared/types/contracts.ts`: Edited **only** via quick PR approved by at least 1 member from another team (Contract Freeze after Phase 0).
  - `alembic/versions/`: Each team generates migrations prefixed by module (`001_core_ee04`, `002_ee07`, `003_ee01`) to prevent revision head collisions.

---

## 18. Parallel Development Strategy & Integration Dependencies

### How 3 Teams Build Simultaneously Without Blocking
1. **Phase 0 Contract & Seed Freeze (Hour 4):**
   - Lock `contracts.py`, `core_*` + `obe_*` + `ews_*` + `lrn_*` schemas, and a **Synthetic Golden Dataset** (`CS301 – Data Structures`, 60 students, 5 COs, 12 POs, 2 PSOs, CIA1 & CIA2 marks, 15-node Concept Graph).
2. **Mock Provider Pattern for EE07 & EE01 (Hours 4–18):**
   - While Team 1 builds PDF parsing and the Attainment UI, Team 2 and Team 3 seed the database directly with the **Golden Dataset** (pre-populated `obe_course_outcomes`, `obe_student_co_scores`) and test against `AssessmentProcessedEvent` fixtures.
   - Team 3 uses a mock `InterventionAssigned` endpoint/fixture to build the diagnostic and adaptive quiz flow while Team 2 builds the risk engine.
3. **Integration Checkpoints:**
   - **Integration Gate 1 (Hour 18):** EE04 real marks upload → emits `AssessmentProcessed` → EE07 populates live risk dashboard (no mocks).
   - **Integration Gate 2 (Hour 24):** EE07 assigns intervention → emits `InterventionAssigned` → EE01 creates live personalized path → Student completes reassessment → emits `ReassessmentCompleted` → EE07 before/after chart & EE04 CQI log update live.

---

## 19. Git / GitHub Repository Structure & Branching Strategy

### Monorepo Directory Structure
```text
acadiq-platform/
├── backend/
│   ├── app/
│   ├── alembic/
│   ├── tests/
│   │   ├── unit/
│   │   ├── contracts/
│   │   └── fixtures/           # Golden synthetic CSVs, sample syllabus & QP PDFs
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── shared/
│   │   └── modules/
│   │       ├── ee04/
│   │       ├── ee07/
│   │       └── ee01/
│   └── package.json
├── docs/
│   └── sample_datasets/
├── plan.md
└── README.md
```

### Branching Strategy (Trunk-Based + Module Feature Branches)
- `main`: Protected demo-ready branch. Only merged after integration smoke tests pass.
- `develop`: Active integration branch.
- Feature branches per pair/task:
  - `feat/core-foundation` (Phase 0 only)
  - `feat/ee04-backend`, `feat/ee04-frontend`
  - `feat/ee07-backend`, `feat/ee07-frontend`
  - `feat/ee01-backend`, `feat/ee01-frontend`
- **PR Rule:** Rebase onto `develop` every 4–6 hours; CI (or pre-merge script) runs `pytest` + `tsc --noEmit` + `vite build`.

---

## 20. Development Milestones & Implementation Roadmap

Assuming a **36-to-48-Hour Hackathon Sprint** (easily scalable to a multi-week build):

| Phase | Time Window | Milestones & Deliverables | Exit Criteria |
|---|---|---|---|
| **Phase 0: Foundation & Contract Freeze** | Hours 0–4 | Repo setup, Supabase Auth/DB provisioned, Alembic migrations for all tables, `contracts.py` locked, `AppShell` + Auth working, Golden Dataset seeded (`CS301`). | All 6 devs can run backend + frontend locally and log in as Admin/Faculty/HOD/Student. |
| **Phase 1: Independent Module Verticals** | Hours 4–18 | **EE04:** Syllabus CO extraction, CO–PO approval matrix, QP parser + Bloom tagging, CSV marks ingestion, deterministic CO/PO/PSO engine.<br>**EE07:** Cohort profiler, explainable risk scorer, risk dashboard & evidence drawer.<br>**EE01:** NetworkX concept graph + viewer, diagnostic probe, adaptive quiz player & mastery updater. | Each module demos end-to-end independently on seeded/uploaded data. |
| **Phase 2: Cross-Module Integration** | Hours 18–26 | Wire live Event Bus (`AssessmentProcessed` → EE07; `InterventionAssigned` → EE01; `ReassessmentCompleted` → EE07 & EE04 CQI logs). Remove all local module mocks. | Uploading a CSV in EE04 updates EE07 risk cards, allows 1-click EE01 assignment, and reflects reassessment improvement back in EE07 & EE04. |
| **Phase 3: Differentiators & Role Polish** | Hours 26–34 | **EE04:** What-If Simulator, Accreditation PDF/JSON Report, HOD Heatmap.<br>**EE07:** Before/After Efficacy Dashboard, Cold-Start assumption badges.<br>**EE01:** Persistent Difficulty escalation to EE07, AI rationale polish.<br>Cached LLM fallback mode enabled. | All 4 user role journeys smooth, responsive, and error-handled. |
| **Phase 4: Hardening & Demo Rehearsal** | Hours 34–42 | End-to-end contract tests, UI polish, reset-demo script (restores clean pre-demo state in 1 command), 2 full dry runs of the 5-minute pitch & live demo. | Zero unhandled exceptions; 100% reproducible demo flow. |

---

## 21. Testing Strategy & Sample Datasets

### 21.1 Testing Pyramid
1. **Deterministic Math Unit Tests (`pytest`, Mandatory 100% Coverage on Math):**
   - Verify CO student score %, target-threshold Level (0/1/2/3), direct+indirect weighted CO attainment, and PO/PSO matrix formula against hand-calculated Excel reference spreadsheets.
   - Verify What-If simulator does **not** mutate stored DB snapshots.
   - Verify EE07 cold-start guardrail (`1` assessment never outputs unexplained `HIGH` risk) and additive risk breakdown sum.
   - Verify EE01 NetworkX ancestor traversal finds `Pointers` when `Stacks & Queues` fails, and mastery updates monotonically.
2. **Cross-Module Contract Tests:**
   - Validate JSON payloads produced by EE04 `AssessmentProcessed` parse cleanly into EE07's consumer, and EE01's `ReassessmentCompleted` updates `ews_intervention_outcomes` + `obe_cqi_logs`.
3. **RBAC & Privacy Tests:**
   - Assert Student JWT receives `403 Forbidden` on `/obe/.../marks/upload` and on another student's `/ews/students/{other_id}/...`.
4. **Frontend Build & Smoke Tests:**
   - `tsc --noEmit` + `npm run build` + Playwright/manual E2E checklist across all 4 roles.

### 21.2 Synthetic Sample Dataset (`docs/sample_datasets/`)
- **Course:** `CS301 – Data Structures & Algorithms` (Semester 3, B.Tech CSE) + partial history for `CS201 – Programming in C` (for prerequisite context).
- **Outcomes:** 5 COs (`CO1` Arrays/Complexity, `CO2` Linked Lists/Pointers, `CO3` Stacks & Queues, `CO4` Trees/BST, `CO5` Graphs/Hashing), 12 POs, 2 PSOs.
- **Concept Graph:** 14 concepts (`Variables & Loops -> Arrays -> Pointers -> Dynamic Memory -> Singly Linked List -> Doubly Linked List -> Stacks -> Queues -> Recursion -> Binary Trees -> BST -> Traversals -> Graphs -> Hashing`).
- **Students:** 60 synthetic students across 4 realistic archetypes:
  - *Consistent High Performers* (20 students)
  - *Concept-Gap Strugglers* (15 students — e.g., failing CO2/CO3 due to Pointers gap, ideal for live demo!)
  - *Declining Trajectory* (10 students — did well in CIA1 Remember questions, dropped sharply in CIA2 Apply questions)
  - *Borderline / Steady* (15 students)
- **Files Prepared:** `CS301_Syllabus.pdf`, `CS301_CIA1_QP.pdf`, `CS301_CIA2_QP.pdf`, `CS301_CIA1_Marks.csv`, `CS301_CIA2_Marks.csv`, `CS301_Exit_Survey.csv`.

---

## 22. Evaluation Metrics & Measurable Success Criteria

| Category | Metric | Target |
|---|---|---|
| **OBE Math Accuracy (EE04)** | Deviation from manual Excel OBE calculation on Golden Dataset | **0.00% error** (exact match to 2 decimal places) |
| **Document Parsing (EE04)** | Question + mark extraction recall on sample PDF QPs | **>= 90%** without manual re-typing |
| **Explainability (EE07 & EE01)** | % of risk alerts & learning paths displaying explicit observed evidence + provenance | **100%** |
| **Risk Transparency (EE07)** | False-high-risk on single-quiz cold-start cases | **0%** (guarded by minimum-evidence rule) |
| **Closed-Loop Latency** | End-to-end time from CSV marks upload → EE07 risk refresh | **< 3 seconds** for 60 students |
| **Remedial Impact (Demo KPI)** | Measurable before-vs-after CO/concept score delta tracked in `ews_intervention_outcomes` | Full lifecycle demonstrated live (`~32% → ~74%`) |

---

## 23. Risks, Technical Challenges, Assumptions & Limitations

### Technical Risks & Mitigations
1. **Unstructured / Scanned Question Paper PDFs:** Real engineering QPs have multi-column tables, OR-choices (`Q1a OR Q1b`), and math symbols.
   - *Mitigation:* Use `pdfplumber` table extraction first + LLM post-structuring into a human-editable review grid (never blind auto-commit); provide clean sample PDFs + OCR fallback for demo reliability.
2. **LLM API Latency, Rate Limits, or Outages During Demo:**
   - *Mitigation:* Cache all LLM JSON responses keyed by prompt+file hash; keep a deterministic `DEMO_CACHE_MODE` toggle so live uploads work smoothly even on slow hackathon Wi-Fi.
3. **Varying Institutional OBE Formulas:** Colleges differ on attainment level slabs, "OR" question denominators, and direct/indirect splits.
   - *Mitigation:* Externalize rules in `obe_attainment_configs` and clearly display the active formula in the UI and accreditation report.
4. **Integration Drift Across 3 Pairs:**
   - *Mitigation:* Lock `shared/contracts.py` at Hour 4, enforce TypeScript strict checks, and run Integration Gate 1 at Hour 18 instead of waiting until the last night.

### Explicit Assumptions & Limitations (Documented for Judges)
- Prototype uses **synthetic/anonymized student data** to comply with academic privacy standards.
- Prerequisite gap detection inside a single semester relies on the course's Concept Graph and available prior marks; multi-year longitudinal institutional ERP integration is modeled via historical course snapshots.
- EE07 risk indicators are **decision-support aids**, not automated pass/fail verdicts.

---

## 24. MVP vs. Future Scope Prioritization

| Tier | Features | Hackathon Commitment |
|---|---|---|
| **Tier 1: Must-Have MVP** | Unified Auth & 4 Roles; Institutional Rule Config; Syllabus CO extraction + CO–PO approval matrix; QP question extraction + Bloom/CO review; CSV marks upload + deterministic CO/PO/PSO attainment; EE07 multi-signal explainable risk dashboard + intervention assignment; EE01 NetworkX concept graph + diagnostic + personalized path + adaptive quiz + reassessment; Closed-loop event sync across all 3 modules. | **100% Built & Integrated** |
| **Tier 2: High-Priority Differentiators** | **What-If Attainment Simulator** (EE04); **Evidence-Backed Accreditation Report Export** (EE04); **Before-vs-After Intervention Efficacy Charts** (EE07); **Assessment Coverage Gap Detector** (EE04); **Persistent Difficulty Escalation** (EE01 → EE07). | **Built in Phase 3** |
| **Tier 3: Advanced Features (If Time Permits)** | Scanned handwritten/image QP OCR; HOD cross-semester cohort comparison; Student self-initiated "Explore Weak Topic" mode; Interactive CO quality rewrite suggestions. | **Stretch Goals** |
| **Tier 4: Future Scope (Post-Hackathon)** | Live ERP/LMS integrations (Moodle, Google Classroom, Canvas webhooks); Automated rubric grading for subjective answers; Institutional multi-campus benchmarking; Mobile companion app for student micro-practice. | **Roadmap Slides Only** |

---

## 25. Hackathon Demonstration Storyline (5-Minute Live Flow)

> **Demo Persona Setup:** *Department of Computer Engineering — `CS301: Data Structures` (60 students), showcasing ONE seamless storyline.*

1. **Minute 0:00–0:45 — The Hook & Problem:** Briefly contrast traditional Excel OBE spreadsheets + late failure notices with **AcadIQ's closed-loop intelligence**.
2. **Minute 0:45–1:50 — EE04 (Course Coordinator → Section Faculty View):**
   - **Course Coordinator** locks COs & `1/2/3` CO–PO–PSO correlation matrix; **Section Faculty** inherits locked COs, attaches CO-mapped lesson material, audits `CIA-2` QP Bloom coverage (*"CO3 only tested at 15% Apply level"*), and uploads `CS301_CIA2_Marks.csv`.
   - Deterministic CO & weighted PO/PSO attainment updates instantly; show **What-If Simulator** previewing how raising CO3 boosts high-weight PO2 (`3`) vs low-weight PO5 (`1`).
3. **Minute 1:50–2:55 — EE07 (Faculty Advisor View):**
   - Switch seamlessly to the **Early Warning** tab (data automatically refreshed from EE04).
   - Click high-risk student **Aarav Sharma** → Show **Explainable Evidence Card** (*CIA1 CO2: 45% → CIA2 CO3: 32%, Apply-level errors, suspected Pointers/Linked List gap—not a black-box score*).
   - Click **"Assign Personalized EE01 Remediation"**.
4. **Minute 2:55–4:05 — EE01 (Student View):**
   - Switch to **Student Login (Aarav)** → Open **My Learning Path** showing the transparent recommendation reason and Faculty's CO-linked study material.
   - Show the **Concept Dependency Graph** tracing `Stacks & Queues → Linked Lists → Pointers (Red Root Gap)`.
   - Answer 2 adaptive practice questions (showing live difficulty adjustment & micro-hint) → Complete the **Adaptive Reassessment** (`74%`).
5. **Minute 4:05–5:00 — Closed Loop Verified (HoD Action Plan → IQAC NBA/Principal Dossier):**
   - Switch to **HoD View**: EE07 Intervention Tracker shows Aarav's **Before (`32%`) → After (`74%`, `+42%`)** delta (`High → Low`), and HoD + Coordinator save a **CQI Action Plan** for next semester.
   - Switch to **IQAC View**: Audit shows 100% compliance & CQI closure across departments, exporting the official **Principal / NBA Accreditation Dossier**.

---
*End of `plan.md` — Ready for Phase 0 environment bootstrap and parallel team execution.*
