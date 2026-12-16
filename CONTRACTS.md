# AcadIQ — Shared Module Contracts (`CONTRACTS.md`)

**Purpose:** Single source of truth for cross-module boundaries, database ownership, shared DTOs/events, API conventions, and RBAC rules across **EE04 (OBE)**, **EE07 (Early Warning)**, and **EE01 (Personalized Learning)**.  
**Governance:** Frozen at **Phase 0 (Hour 4)**. Any breaking change requires a PR approved by **at least 1 member from each affected module**.

---

## 1. Module Ownership & Database Access Matrix

> **Hard Rule:** A module may **WRITE** only to tables it owns. Cross-module updates MUST go through the internal Event Bus (`core/event_bus.py`) or `obe_cqi_logs` append contract.

| Table Prefix | Owner | EE04 | EE07 | EE01 |
|---|---|---|---|---|
| `core_*` (Institutions, Users, Courses, `core_course_instructors`, Enrollments, POs) | **Shared Core** | Read / Write (Setup) | Read Only | Read Only |
| `obe_*` (Configs, COs, `1/2/3` Mappings, `obe_lesson_plans`, QPs, Marks, Attainment, `obe_cqi_action_plans`) | **EE04** | **Read / Write** | Read Only (DTOs) | Read Only (COs & Lesson Materials) |
| `obe_cqi_logs` (Closed-loop CQI evidence) | **EE04 (Log)** | Read / Write | Append via Event | Append via Event |
| `ews_*` (`ews_risk_configs`, Risk Profiles, History, Interventions + `sessions_log`, Outcomes) | **EE07** | Read (Aggregate CQI) | **Read / Write** | Read Only (`InterventionAssigned` DTO) |
| `lrn_*` (Concepts, DAG Edges, CO Map, Mastery, Learning Paths, Steps, Quiz Attempts) | **EE01** | Read (Concept Tags) | Read (Persistent Flags) | **Read / Write** |

---

## 2. Canonical Enums & Provenance Standards

Every API payload and UI indicator must use these exact string enums (defined in `backend/app/shared/contracts.py` and mirrored in `frontend/src/shared/types/contracts.ts`):

- **Roles (`UserRole`):** `ADMIN` | `FACULTY` | `HOD` | `IQAC` | `STUDENT`
  - *Course Coordinator* is represented by `core_course_instructors.is_coordinator = true` (a Faculty user granted coordinator authority for that specific course).
- **Provenance (`DataProvenance`):** `OBSERVED` | `AI_SUGGESTED` | `APPROVED` | `PREDICTED`
- **Approval Status (`ApprovalStatus`):** `AI_SUGGESTED` | `APPROVED` | `MODIFIED` | `REJECTED`
- **Risk Tier (`RiskTier`):** `LOW` | `MEDIUM` | `HIGH` | `INSUFFICIENT_DATA`
- **Correlation Level (`CorrelationLevel`):** `0` (None) | `1` (Low) | `2` (Moderate) | `3` (High)

---

## 3. Shared Event Contracts (In-Process Event Bus)

### 3.1 `AssessmentProcessedEvent` (EE04 → EE07 & EE01)
Emitted by EE04 after Coordinator/Faculty marks ingestion completes deterministic CO/PO calculation.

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
- **EE07 Consumer (`on_assessment_processed`):** Recomputes `ews_student_risk_profiles` and appends `ews_risk_history`.
- **EE01 Consumer (`on_assessment_processed`):** Initializes/updates `lrn_student_mastery` for observed `concept_tags` with `provenance = "OBSERVED"`.

### 3.2 `InterventionAssignedEvent` (EE07 → EE01)
Emitted by EE07 when Faculty/Coordinator assigns an `EE01_PATH` or `PREREQ_BRIDGE` intervention.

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
- **EE01 Consumer (`on_intervention_assigned`):** Creates `lrn_learning_paths` (`status = "DIAGNOSING"`), pulls matching Faculty study materials from `obe_lesson_plans`, and queues the prerequisite diagnostic step.

### 3.3 `ReassessmentCompletedEvent` (EE01 → EE07 & EE04)
Emitted by EE01 when a student completes an adaptive reassessment step.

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
- **EE07 Consumer (`on_reassessment_completed`):** Writes `ews_intervention_outcomes`, updates `ews_interventions.status`, and refreshes `ews_student_risk_profiles`.
- **EE04 Consumer (`on_reassessment_completed`):** Appends an anonymized record to `obe_cqi_logs`. **Never mutates `obe_student_question_marks` or official university exam attainment.**

### 3.4 `PersistentDifficultyEscalatedEvent` (EE01 → EE07)
Emitted when a student fails adaptive remediation `>= 3` times without mastery reaching `0.50`.

```json
{
  "event_type": "PersistentDifficultyEscalated",
  "version": "1.0",
  "student_id": "uuid",
  "course_id": "uuid",
  "intervention_id": "uuid",
  "concept_id": "uuid",
  "concept_name": "Pointers & Memory References",
  "attempts_count": 3,
  "current_mastery": 0.35,
  "escalated_at": "2026-10-26T14:15:00Z"
}
```
- **EE07 Consumer:** Marks `ews_interventions.status = "ESCALATED"` and alerts Faculty for 1:1 office-hours intervention.

---

## 4. API & Error Format Conventions

- **Base URL:** `/api/v1` (`core`, `obe`, `ews`, `learning`)
- **IDs & Dates:** UUID v4 strings; ISO-8601 UTC timestamps (`YYYY-MM-DDTHH:MM:SSZ`).
- **Standard Error Payload:**
```json
{
  "error": {
    "code": "FORBIDDEN_COORDINATOR_ONLY",
    "message": "Only the assigned Course Coordinator can lock Course Outcomes.",
    "details": { "course_id": "uuid" }
  }
}
```
- **RBAC Enforcement:**
  - Every endpoint requires `Depends(get_current_user)` + `Depends(require_role([...]))`.
  - Course Coordinator endpoints check `core_course_instructors.is_coordinator == True`.
  - Student endpoints enforce `current_user.id == student_id` (403 otherwise).
  - IQAC endpoints return **anonymized cohort/CQI summaries** (no student PII).
