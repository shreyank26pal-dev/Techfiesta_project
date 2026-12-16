# AcadIQ — Team Collaboration & Git Workflow Guide (`CONTRIBUTING.md`)

**Purpose:** Keep all **6 team members (3 pairs)** shipping in parallel across **EE04**, **EE07**, and **EE01** without merge conflicts, broken builds, or database migration collisions.

---

## 1. Directory & Module Ownership Map

> **Golden Rule:** Work strictly inside your assigned module folders. Do **not** edit another team's module directory or `shared/contracts` without cross-team sign-off.

| Team / Member | Backend Ownership (`backend/app/`) | Frontend Ownership (`frontend/src/`) |
|---|---|---|
| **Team 1 — M1 (EE04 Backend)** | `core/*`, `shared/*`, `modules/ee04_obe/*`, `tests/unit/test_ee04_*` | — |
| **Team 1 — M2 (EE04 Frontend)** | — | `shared/*` (`AppShell`, `AuthPage`, `ProvenanceBadge`), `modules/ee04/*` |
| **Team 2 — M3 (EE07 Backend)** | `modules/ee07_ews/*`, `tests/unit/test_ee07_*` | — |
| **Team 2 — M4 (EE07 Frontend)** | — | `modules/ee07/*` |
| **Team 3 — M5 (EE01 Backend)** | `modules/ee01_learning/*`, `tests/unit/test_ee01_*` | — |
| **Team 3 — M6 (EE01 Frontend)** | — | `modules/ee01/*` |

### Shared Files Requiring Cross-Team Review
Any edit to these files must be announced to the team and approved by at least **1 reviewer from another module**:
1. `CONTRACTS.md`
2. `backend/app/shared/contracts.py` & `frontend/src/shared/types/contracts.ts`
3. `backend/app/main.py` & `frontend/src/App.tsx` (router registration only)
4. `backend/alembic/versions/*` (database migrations)
5. `backend/requirements.txt` & `frontend/package.json`

---

## 2. Branching & Merging Strategy

```text
main        (Protected — demo-ready only; updated from develop after smoke tests)
 └── develop (Active integration branch — rebase onto this every 4–6 hours)
      ├── feat/core-foundation   (Phase 0 bootstrap only)
      ├── feat/ee04-backend      (M1)
      ├── feat/ee04-frontend     (M2)
      ├── feat/ee07-backend      (M3)
      ├── feat/ee07-frontend     (M4)
      ├── feat/ee01-backend      (M5)
      └── feat/ee01-frontend     (M6)
```

### Daily / Sprint Git Rules
1. **Never commit directly to `main` or `develop`.** Always open a short-lived PR from your feature branch into `develop`.
2. **Rebase frequently (every 4–6 hours):**
   ```bash
   git fetch origin
   git rebase origin/develop
   ```
3. **Never force-push `main` or `develop`.**
4. **Keep PRs small & scoped** (1 endpoint group or 1 page/component per PR) so rebases stay trivial.

---

## 3. Database Migration Protocol (Zero Alembic Conflicts)

To prevent competing Alembic heads across 3 backend developers:
1. **Phase 0 Single Baseline Migration:** All initial tables (`core_*`, `obe_*`, `ews_*`, `lrn_*`) are created together in `0001_initial_schema.py` during Phase 0.
2. **If you need a schema change after Phase 0:**
   - Pull latest `develop` first.
   - Verify a single head exists: `alembic heads` (must print exactly 1 revision).
   - Coordinate in team chat before running `alembic revision --autogenerate -m "ee07_add_xyz"` and merge that migration PR promptly.
3. **Never edit an already-merged migration file.**

---

## 4. Parallel Development Without Blocking

- **Use the Golden Dataset Seed:** Run `python -m app.seeds.golden_cs301` so EE07 and EE01 developers always have realistic `CS301` COs, `1/2/3` mappings, 60 synthetic students, and CIA1/CIA2 scores in Postgres—even while EE04's PDF parser UI is still in progress.
- **Test Against Contract Fixtures:** Use `backend/tests/fixtures/` JSON payloads (`assessment_processed.json`, `intervention_assigned.json`, `reassessment_completed.json`) to unit-test event handlers locally before Integration Gates.
- **No Duplicate Utilities:** Reuse `shared/llm_client.py` (do not instantiate separate Gemini/OpenAI clients inside module folders) and `frontend/src/shared/` UI components (`DataTable`, `MetricCard`, `ProvenanceBadge`).

---

## 5. Commit Message Convention

Use Conventional Commits scoped to your module:
- `feat(ee04): add weighted CO-PO attainment engine`
- `feat(ee07): implement explainable risk scorer with cold-start guard`
- `feat(ee01): add NetworkX prerequisite gap diagnosis`
- `fix(core): enforce coordinator role check on CO lock endpoint`
- `contract: add PersistentDifficultyEscalatedEvent v1.0`
- `docs: update workflow and role matrix in plan.md`

---

## 6. Pre-PR Checklist (Run Before Opening Any PR)

**Backend:**
- [ ] `pytest` passes (`unit/` + `contracts/`).
- [ ] All new endpoints include RBAC guards (`require_role`) and Pydantic response schemas.
- [ ] No LLM call computes attainment or risk math directly.
- [ ] No secrets or `.env` files staged (`git status` verified).

**Frontend:**
- [ ] `npx tsc --noEmit` passes with zero TypeScript errors.
- [ ] `npm run build` succeeds cleanly.
- [ ] All AI-generated or predicted values render `ProvenanceBadge`.
- [ ] No edits outside `frontend/src/modules/<your-module>/` (unless coordinated PR).
