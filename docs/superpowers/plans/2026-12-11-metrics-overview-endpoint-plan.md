# Metrics overview endpoint (`GET /metrics/overview`) Implementation Plan — Issue #114

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a read-only FastAPI endpoint `GET /metrics/overview?job_id=&from=&to=` that computes the seven dashboard metrics from SQLAlchemy models, with indexes on the hot columns and route tests on a hand-computed fixture dataset.

**Architecture:** Six dependency models (JobOpening, Candidate, Application, StageChange, Interview, Scorecard) are defined in `backend/app/models/` exactly as their sibling tickets specify (those tickets are unmerged — see Global Constraints), and one new router `backend/app/routers/metrics.py` performs ORM `func.count`/`func.avg` aggregations. The response contract is the one already consumed by the merged #115 frontend (`frontend/src/types/metrics.ts`).

**Tech Stack:** FastAPI + SQLAlchemy 2.x (existing `Base`/engine from `app/database.py`), pytest + `TestClient`, ruff.

**Spec:** `docs/superpowers/specs/2026-12-11-metrics-overview-endpoint-design.md`

## Global Constraints

- **Dependencies #96/#109 (and #95, #107, #71, #48, #54/#89) are NOT merged.** The backend today has only `health`, `resumes`, `generate` routers and one model (`Resume`). This plan defines the six models locally per the sibling-ticket field lists (spec D1); if a sibling has merged before this PR lands, **their** model definition wins — drop the duplicate here and adjust imports.
- Do **not** modify any `frontend/` file. Do not add dependencies (`backend/requirements.txt` is unchanged). No `tests/conftest.py`.
- Follow `AGENTS.md`: snake_case files/functions, stdlib → third-party → local import order (ruff-enforced), full type annotations, `logging` not `print`, no raw SQL (SECURITY.md — ORM `func` expressions only).
- Metric definitions, stage order and empty-state semantics are fixed by the spec (D2/D3): stage order `applied → screening → interview → offer → hired → rejected`; active stages = `applied|screening|interview|offer`; `offer_acceptance_rate` is a 0–1 fraction or `null`; empty DB → zeros + `null` + empty lists, HTTP 200.
- Install only with the project's own commands (`make install`, or in this sandbox: `python3 -m venv /workspace/.venv` once, then `/workspace/.venv/bin/pip install -r backend/requirements.txt`; frontend `cd frontend && npm ci`); never delete or regenerate lockfiles or dependency dirs.
- **Baseline verified 2026-12-11:** `cd backend && pytest` → 22 passed. `cd frontend && npm ci && npm test` → 43/43 passed; `npm run lint` and `npx tsc --noEmit` exit 0. `cd backend && ruff check .` → **FAILS on main with 11 pre-existing errors** (`I001` in `app/database.py`, `app/main.py`, `app/routers/health.py`, `migrations/init_db.py`; `UP017` in `app/routers/health.py`; `B008` ×5, `ASYNC230`, `DTZ003` in `app/routers/resumes.py`) — tracked as #43. Verification for this ticket is "no NEW ruff errors", not exit 0 (spec D7).
- **Do not fix pre-existing ruff debt** except the import order of `app/main.py`, which this ticket edits anyway.

## Review Focus

Input classes the spec implies that a user (or the merged #115 UI) will exercise and that are most likely to bite:

1. **`job_id` sent as a job title, not an int** — the shipped frontend does exactly this (`MetricsFilters.tsx` sets `<option value={title}>`); the endpoint must resolve it or the dashboard's job filter silently breaks. → Task 3 `test_job_id_accepts_title_string`.
2. **Unknown `job_id` (int or title)** — expected 404 with a structured detail, not silent zeros and not a 500. → Task 3 `test_unknown_job_returns_404`.
3. **Half-open date windows** — `from` without `to` and `to` without `from` must each bound correctly (inclusive, end-of-day), not return nothing or everything. → Task 3 `test_from_to_filter_bounds_avg_days`, `test_from_only_filter`.
4. **A job with applications but no submitted scorecards** — its row appears with `avg_score: null` (the frontend renders `—`), not dropped and not crashing. → Task 2 fixture (Job B) + Task 3 `test_overview_matches_fixture_values`.
5. **Week window on `interviews_this_week`** — Monday 00:00 through Sunday end-of-day UTC; a cancelled interview inside the week does not count; computation must be wall-clock-independent in tests. → Task 2 `_seed_fixture(db, now)` + Task 3 `test_overview_matches_fixture_values`.

---

### Task 1: Dependency models + shared stage vocabulary

**Files:**
- Create: `backend/app/models/job_opening.py`, `backend/app/models/candidate.py`, `backend/app/models/application.py`, `backend/app/models/stage_change.py`, `backend/app/models/interview.py`, `backend/app/models/scorecard.py`
- Modify: `backend/app/main.py` (import the models so `create_all` registers them; fix this file's import order per D7)
- Test: `backend/tests/test_metrics_models.py`

**Interfaces:**
- Consumes: `app.database.Base` (existing).
- Produces: model classes `JobOpening`, `Candidate`, `Application`, `StageChange`, `Interview`, `Scorecard`; constants in `app/models/application.py`: `STAGES: list[str] = ["applied", "screening", "interview", "offer", "hired", "rejected"]` and `ACTIVE_STAGES: list[str] = ["applied", "screening", "interview", "offer"]`. Column names/types exactly as the sibling tickets specify (spec Context), all with `index=True` where noted:
  - `JobOpening` (`job_openings`): id, title (String 255, index), department (String 255, nullable), location (String 255, nullable), employment_type (String, nullable), seniority_level (String, nullable), key_skills (JSON, nullable), description (Text, nullable), status (String, index), openings_count (Integer, default 1), created_at, updated_at
  - `Candidate` (`candidates`): id, full_name (String 255, nullable=False), email (String 255, unique, nullable), phone (nullable), linkedin_url (String 512, nullable), location (nullable), created_at, updated_at
  - `Application` (`applications`): id, candidate_id FK→`candidates.id` (index), job_id FK→`job_openings.id` (index), stage (String, index), rejection_reason (String 512, nullable), created_at, updated_at, `UniqueConstraint("uq_candidate_job", candidate_id, job_id)`
  - `StageChange` (`stage_changes`): id, application_id FK→`applications.id` (index), from_stage (String, nullable), to_stage (String), changed_at (DateTime, default `datetime.utcnow`, index), note (String 512, nullable)
  - `Interview` (`interviews`): id, application_id FK→`applications.id` (index), session_id (Integer, nullable — plain column, no FK: the `sessions` table does not exist yet), scheduled_at (DateTime, index), duration_minutes (Integer, nullable), interviewers (JSON, nullable), format (String, nullable), location_or_link (String 512, nullable), status (String)
  - `Scorecard` (`scorecards`): id, interview_id FK→`interviews.id` (index), interviewer (String 255), ratings (JSON, nullable), overall_recommendation (String, nullable), summary_notes (Text, nullable), submitted_at (DateTime, nullable — null = draft), created_at, updated_at
  All non-nullable timestamps: `Column(DateTime, default=datetime.utcnow, nullable=False)`. Reuse `from app.database import Base` (same as `app/models/resume.py`); do not create a second `declarative_base`.

- [ ] **Step 1: Write the failing test** — `backend/tests/test_metrics_models.py`:

```python
"""Model registration and table-creation smoke tests for the metrics dependency models."""
from sqlalchemy import inspect

from app.database import Base, engine


def test_all_metrics_tables_are_registered():
    """Base.metadata must know every table the metrics endpoint aggregates over."""
    expected = {
        "job_openings", "candidates", "applications",
        "stage_changes", "interviews", "scorecards",
    }
    assert expected.issubset(Base.metadata.tables.keys())


def test_create_all_creates_metrics_tables_with_indexes():
    """Base.metadata.create_all must create the six new tables with their indexes."""
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    assert "applications" in inspector.get_table_names()
    cols = {c["name"] for c in inspector.get_columns("applications")}
    assert {"candidate_id", "job_id", "stage", "rejection_reason"} <= cols
    indexed = {i["name"] for i in inspector.get_indexes("applications")}
    assert "ix_applications_job_id" in indexed
    Base.metadata.drop_all(bind=engine)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && /workspace/.venv/bin/python -m pytest tests/test_metrics_models.py -v`
Expected: FAIL — assertion: the six tables are not in `Base.metadata.tables`.

- [ ] **Step 3: Implement the six model modules + `main.py` import**

Create the files per the Interfaces block. `id = Column(Integer, primary_key=True, index=True)` on each. `STAGES`/`ACTIVE_STAGES` live in `app/models/application.py`. In `app/main.py`, add `from app.models import application, candidate, interview, job_opening, scorecard, stage_change  # noqa: F401 — registers models with Base` next to the existing `from app.models import resume` line, and reorder this file's imports so `ruff check app/main.py` is clean (D7).

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && /workspace/.venv/bin/python -m pytest tests/test_metrics_models.py -v`
Expected: 2 passed.

- [ ] **Step 5: Verify migration still works and is idempotent**

Run: `cd backend && /workspace/.venv/bin/python -m migrations.init_db && /workspace/.venv/bin/python -m migrations.init_db && git status --porcelain`
Expected: `Database initialised.` twice; `git status --porcelain` shows nothing (the created `hireiq.db` is gitignored — if it shows up, delete it and report).

- [ ] **Step 6: Commit**

```bash
git add backend/app/models/ backend/app/main.py backend/tests/test_metrics_models.py
git commit -m "feat: add pipeline and interview models for metrics #114"
```

### Task 2: Metrics fixture dataset + empty-DB test

**Files:**
- Create: `backend/tests/test_metrics.py`
- (No product code yet — the endpoint lands in Task 3; this task pins the shared fixture and the empty-DB contract.)

**Interfaces:**
- Consumes: models from Task 1; `app.main.app` (pattern: `client = TestClient(app)` at module scope).
- Produces: module-level constant `FIXTURE_NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)` (Wednesday, mid-week) and helper `_seed_fixture(db: Session, now: datetime) -> None`, both reused by Task 3 in the same file.

- [ ] **Step 1: Write the failing test** — `backend/tests/test_metrics.py` with an autouse `reset_db` fixture exactly like `tests/test_resumes.py` (create_all/drop_all on the shared engine), plus: clear `app.dependency_overrides` in the fixture teardown. Then the empty-DB test:

```python
def test_empty_db_returns_zeros():
    """GET /metrics/overview on an empty DB returns 200 with zeros and nulls."""
    response = client.get("/metrics/overview")
    assert response.status_code == 200
    data = response.json()
    assert data == {
        "open_jobs_count": 0,
        "active_candidates_count": 0,
        "interviews_this_week": 0,
        "offer_acceptance_rate": None,
        "stages": [],
        "avg_days_per_stage": [],
        "average_score_per_job": [],
    }
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && /workspace/.venv/bin/python -m pytest tests/test_metrics.py -v`
Expected: FAIL — 404 (route does not exist).

- [ ] **Step 3: Fill in `_seed_fixture(db, now)`** — the hand-computed fixture below (create rows in FK order: Jobs → Candidates → Applications → StageChanges → Interviews → Scorecards). Interview `scheduled_at` values are computed from the Monday 00:00 of the week containing `now` (Review Focus #5), so `interviews_this_week == 1` regardless of the wall clock.

**Fixture (all December 2026 unless noted; hand-computed answers in bold):**

- Jobs: **A** `Senior Engineer` status `open`; **B** `Data Analyst` status `closed` → `open_jobs_count = 1`.
- Candidates 1–6; applications: a1 `applied`, a2 `screening`, a3 `interview`, a4 `hired`, a5 `rejected` (Job B, `rejection_reason="No fit"`), a6 `offer`. All Job A except a5 → `active_candidates_count = 4` (a1–a4, a6; a5 terminal), `stages = [applied:1, screening:1, interview:1, offer:1, hired:1, rejected:1]`, per-job candidate counts A=5, B=1.
- Application `created_at`: a1 11-30T00:00, a2 12-01T00:00, a3 12-02T00:00, a4 12-03T00:00, a5 12-04T00:00, a6 12-05T00:00.
- Stage changes (`changed_at`). Canonical rule: for each `StageChange`, days =
  `changed_at − (previous StageChange.changed_at of the same application, or
  Application.created_at if none)`; group by `to_stage` and average. So "days in stage X"
  = time the application spent in the stage it moved **into**:
  - a1 → screening @ 12-02T00:00: 12-02 − created 11-30 = 2.0
  - a2 → screening @ 12-01T00:00: 12-01 − created 12-01 = 0.0; → interview @ 12-04T00:00:
    12-04 − 12-01 = 3.0
  - a3 → interview @ 12-05T00:00: 12-05 − created 12-02 = 3.0
  - a4 → offer @ 12-06T00:00: 12-06 − created 12-03 = 3.0; → hired @ 12-08T12:00:
    12-08T12:00 − 12-06 = 2.5
  - a5 → rejected @ 12-05T00:00: 12-05 − created 12-04 = 1.0
  - a6 → offer @ 12-07T00:00: 12-07 − created 12-05 = 2.0
  → unfiltered `avg_days_per_stage` (STAGES order, no `applied` row — nothing ever moved
  INTO applied) = `[{screening, 1.0}, {interview, 3.0}, {offer, 2.5}, {hired, 2.5},
  {rejected, 1.0}]` (screening = (2.0+0.0)/2; interview = (3.0+3.0)/2; offer = (3.0+2.0)/2).
- Interviews: i1 (a3) `scheduled_at` = Monday-of-week + 12h (counts); i2 (a2) = week start − 1 day (outside); i3 (a3) status `cancelled`, = week start + 2 days (inside window but cancelled → excluded) → `interviews_this_week = 1`.
- Scorecards: two submitted (`submitted_at` set) on i1, ratings `[{"category": "technical", "index": 0, "score": 4, "notes": ""}]` and `[{"category": "technical", "index": 0, "score": 3, "notes": ""}, {"category": "behavioural", "index": 0, "score": 5, "notes": ""}]` → per-card means 4.0 and 4.0 → Job A `avg_score = 4.0`, Job B `avg_score = None` (Review Focus #4).
- Offer acceptance: ever-in-offer = {a4, a6} (via `stage_changes.to_stage == "offer"`), currently hired among them = {a4} → `offer_acceptance_rate = 0.5`.
- `avg_days_per_stage` summary (STAGES order; no `applied` row — nothing moves INTO applied): `[{screening, 1.0}, {interview, 3.0}, {offer, 2.5}, {hired, 2.5}, {rejected, 1.0}]`.

The empty-DB test seeds nothing. No endpoint value assertions yet — Task 3 adds them.

- [ ] **Step 4: Run test to verify it still fails the same way**

Run: `cd backend && /workspace/.venv/bin/python -m pytest tests/test_metrics.py::test_empty_db_returns_zeros -v`
Expected: FAIL with 404 — confirms the failure is the missing route, not a fixture bug.

- [ ] **Step 5: Commit**

```bash
git add backend/tests/test_metrics.py
git commit -m "test: add metrics endpoint fixture and empty-db test #114"
```

### Task 3: `GET /metrics/overview` implementation + filter/error tests

**Files:**
- Create: `backend/app/routers/metrics.py`
- Modify: `backend/app/main.py` (register the router)
- Test: `backend/tests/test_metrics.py` (extend)

**Interfaces:**
- Consumes: models + `STAGES` from Task 1; the `get_db` generator pattern from `app/routers/resumes.py` (define an identical local `get_db()` in `metrics.py` — do not refactor `resumes.py`, that is #43 territory); `FIXTURE_NOW`, `_seed_fixture`, `client` from Task 2 (same file).
- Produces: `router = APIRouter(prefix="/metrics", tags=["metrics"])` exposing `GET /overview` (note: **not** `/metrics/overview` on the route decorator — the prefix supplies `/metrics`) returning the dict contract of spec D2. Inside `metrics.py`:
  - `_now() -> datetime` — returns `datetime.now(UTC)`; a module-level function so tests override it via `app.dependency_overrides[metrics._now]`.
  - `_resolve_job(db: Session, job_id: str) -> JobOpening` — integer string → match `JobOpening.id`; otherwise match `JobOpening.title` exactly; no match → `HTTPException(status_code=404, detail="Job not found.")`.
  - `_week_window(now: datetime) -> tuple[datetime, datetime]` — (Monday 00:00 of `now`'s week, following Monday 00:00 exclusive), both tz-aware UTC.
  - Route: `def get_metrics_overview(job_id: str | None = None, date_from: date | None = Query(None, alias="from"), date_to: date | None = Query(None, alias="to"), db: Session = Depends(get_db), now: datetime = Depends(_now)) -> dict`.
  - Private per-metric helpers: `_open_jobs_count`, `_stage_counts`, `_active_candidates`, `_interviews_this_week`, `_avg_days_per_stage`, `_offer_acceptance_rate`, `_average_score_per_job` — each `(db: Session, ...)` with the filter args they need; ORM `func.count`/`func.avg`/`func.sum` only.

- [ ] **Step 1: Write the failing tests** — append to `backend/tests/test_metrics.py`:

```python
def test_overview_matches_fixture_values():
    """Happy path: every field equals the hand-computed fixture answer."""
    # seed via the autouse-fixture session with _seed_fixture(db, FIXTURE_NOW)
    # and override metrics._now to return FIXTURE_NOW
    data = client.get("/metrics/overview").json()
    assert data["open_jobs_count"] == 1
    assert data["active_candidates_count"] == 4
    assert data["interviews_this_week"] == 1
    assert data["offer_acceptance_rate"] == 0.5
    assert data["stages"] == [
        {"stage": "applied", "count": 1}, {"stage": "screening", "count": 1},
        {"stage": "interview", "count": 1}, {"stage": "offer", "count": 1},
        {"stage": "hired", "count": 1}, {"stage": "rejected", "count": 1},
    ]
    assert data["avg_days_per_stage"] == [
        {"stage": "screening", "avg_days": 1.0},
        {"stage": "interview", "avg_days": 3.0},
        {"stage": "offer", "avg_days": 2.5},
        {"stage": "hired", "avg_days": 2.5},
        {"stage": "rejected", "avg_days": 1.0},
    ]
    assert data["average_score_per_job"] == [
        {"job_id": 1, "job_title": "Senior Engineer", "candidates": 5, "avg_score": 4.0},
        {"job_id": 2, "job_title": "Data Analyst", "candidates": 1, "avg_score": None},
    ]


def test_job_id_int_filter():
    """job_id=1 scopes stages, acceptance and the score row to job A only."""
    # seed; GET ?job_id=1 → 200:
    #   stages sum == 5 (a1–a4, a6 — a5 is on job B)
    #   offer_acceptance_rate == 0.5 (ever-in-offer {a4,a6} both on job A)
    #   average_score_per_job == [<job A row>] exactly


def test_job_id_accepts_title_string():
    """The #115 UI sends job titles: job_id='Senior Engineer' equals job_id=1."""
    # seed; data_title = GET ?job_id=Senior Engineer; data_id = GET ?job_id=1
    assert data_title == data_id


def test_unknown_job_returns_404():
    """Unknown int id and unknown title both 404 with structured detail."""
    response = client.get("/metrics/overview", params={"job_id": "999"})
    assert response.status_code == 404
    assert response.json()["detail"] == "Job not found."
    response = client.get("/metrics/overview", params={"job_id": "Nonsense Role"})
    assert response.status_code == 404


def test_from_to_filter_bounds_avg_days():
    """Only stage transitions with changed_at inside [from 00:00, to 24:00) count."""
    # seed; GET ?from=2026-12-05&to=2026-12-08 → transitions inside the window:
    # a3→interview 12-05 (3.0), a4→offer 12-06 (3.0), a4→hired 12-08T12:00
    # (2.5), a5→rejected 12-05 (1.0), a6→offer 12-07 (2.0)
    # → [{interview, 3.0}, {offer, 2.5}, {hired, 2.5}, {rejected, 1.0}]
    #   (offer = (3.0+2.0)/2) in STAGES order


def test_from_only_filter():
    """from without to is a valid half-open window (Review Focus #3)."""
    # seed; GET ?from=2026-12-07 → 200; excludes transitions before 12-07
    # (a1 screening, a2 screening+interview, a3 interview, a4 offer) and contains
    # only a4→hired 12-08T12:00 (2.5) and a6→offer 12-07 (2.0)
    # → [{offer, 2.0}, {hired, 2.5}] in STAGES order


def test_invalid_date_returns_422():
    """from=not-a-date is FastAPI's standard validation error."""
    response = client.get("/metrics/overview", params={"from": "not-a-date"})
    assert response.status_code == 422
```

  (Fill in the `...` scaffolding: seed inside each test using the autouse fixture's session and the `app.dependency_overrides[metrics._now]` override described in Task 2 Step 3's comment block; the assertion comments above are the exact values — transcribe them into `assert` statements.)

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && /workspace/.venv/bin/python -m pytest tests/test_metrics.py -v`
Expected: every test in the file FAILs with 404 (route missing).

- [ ] **Step 3: Implement `backend/app/routers/metrics.py`**

Module docstring; imports stdlib → third-party → local; `STAGES` imported from `app.models.application`; local `get_db()` per the resumes.py pattern; `_now`, `_week_window`, `_resolve_job` and the seven per-metric helpers with the signatures in the Interfaces block. Rules the tests do not fully pin:
- `from`/`to` are expanded to `datetime.combine(d, time.min)` and the day **after** `to` at 00:00 exclusive (D5: naive storage vs tz-aware `now` — compare on naive UTC by stripping tzinfo from `_now()` output once, in `_week_window` and the window expansion, and note it in a comment).
- `avg_days` rounded to 2 decimals with `round(x, 2)`; `offer_acceptance_rate` rounded to 3; both `None` when the denominator is 0.
- `stages` and `avg_days_per_stage` lists are ordered by `STAGES` (skip stages with no rows — the empty-DB test asserts `[]`, the fixture test asserts only non-empty stages in order).
- `average_score_per_job` lists jobs in id order; `candidates` = count of that job's applications; `avg_score` = mean over submitted scorecards of the mean of non-null `ratings[].score`, `None` when the job has no submitted scorecards (D3).
- Full type annotations on every function; no `except: pass`; no `print`.

- [ ] **Step 4: Register the router in `app/main.py`**

Add `metrics` to the existing `from app.routers import ...` line and `app.include_router(metrics.router)` after the other includes. Keep this file ruff-clean.

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && /workspace/.venv/bin/python -m pytest tests/test_metrics.py -v`
Expected: 8 passed (1 from Task 2 + 7 from Step 1).

- [ ] **Step 6: Full backend suite + ruff on new/changed files**

Run: `cd backend && /workspace/.venv/bin/python -m pytest -q`
Expected: 22 baseline tests + the new ones, all passed (was `22 passed`).

Run: `cd backend && /workspace/.venv/bin/ruff check app/routers/metrics.py app/models/ tests/test_metrics.py tests/test_metrics_models.py app/main.py`
Expected: exit 0, no errors. Whole-repo `ruff check .` will still report the pre-existing errors in `database.py`, `health.py`, `resumes.py`, `init_db.py` — do not fix (spec D7, #43).

- [ ] **Step 7: Commit**

```bash
git add backend/app/routers/metrics.py backend/app/main.py backend/tests/test_metrics.py
git commit -m "feat: add GET /metrics/overview endpoint #114"
```

### Task 4: Full verification gate

**Files:** none modified.

**Interfaces:** consumes everything from Tasks 1–3.

- [ ] **Step 1: Install with the project's own commands** — `cd backend && /workspace/.venv/bin/pip install -r requirements.txt` (already satisfied if the venv was used all along) and `cd frontend && npm ci`. Expected: success; `git status --porcelain` empty (restore any dirtied tracked file with `git checkout -- <file>` before continuing).
- [ ] **Step 2:** `cd backend && /workspace/.venv/bin/python -m pytest` → all pass (baseline was 22; expect ~31 now: 22 + 2 models + 1 empty-DB + 7 filter/value tests, minus any consolidation the implementer made).
- [ ] **Step 3:** `cd backend && /workspace/.venv/bin/ruff check .` → the pre-existing error set only (minus `app/main.py`'s `I001`, fixed by this branch). Compare against the baseline list in Global Constraints; any NEW error must be fixed in the new code, not suppressed.
- [ ] **Step 4:** `cd frontend && npm test` → 43/43; `npm run lint` → exit 0; `npx tsc --noEmit` → exit 0. This is a backend-only PR — any frontend change means scope creep.
- [ ] **Step 5:** `cd backend && /workspace/.venv/bin/python -m migrations.init_db` run twice → prints `Database initialised.` both times (idempotent).
- [ ] **Step 6:** No commit — record the results in the PR description. PR title: `#114: Metrics overview endpoint`; body must contain `Closes #114`. One PR; no spec-only PR.

## Handover

**Approach:** Define the six dependency models (JobOpening, Candidate, Application, StageChange, Interview, Scorecard) in `backend/app/models/` exactly per their sibling tickets (#54/#78/#95/#96/#107/#109), because none of #95/#96/#107/#109 has merged yet. Implement one read-only router `backend/app/routers/metrics.py` with ORM aggregate queries (`func.count`/`func.avg`) and indexes on the hot columns, matching the response contract the already-merged #115 frontend consumes (`frontend/src/types/metrics.ts`). Tests: route tests in `backend/tests/test_metrics.py` on a hand-computed fixture dataset covering happy path, empty DB, both filters, int-vs-title `job_id`, 404 unknown job and 422 invalid date.

**Key files:**
- `backend/app/models/{job_opening,candidate,application,stage_change,interview,scorecard}.py` (new)
- `backend/app/routers/metrics.py` (new)
- `backend/app/main.py` (edit — model + router registration, import order fixed)
- `backend/tests/test_metrics.py`, `backend/tests/test_metrics_models.py` (new)
- Contract reference (read-only): `frontend/src/types/metrics.ts`, `frontend/src/__tests__/DashboardPage.test.tsx`

**Test command:** `cd backend && pytest` (sandbox: `/workspace/.venv/bin/python -m pytest` from `backend/`)
**Lint command:** `cd backend && ruff check .` — expect the 11 pre-existing errors minus `main.py`'s I001; new files must be clean via `ruff check <new files>`
**Typecheck command:** none for the backend (no mypy configured); frontend `cd frontend && npx tsc --noEmit` must stay exit 0

**Baseline failures that already exist (do not fix — #43):**
- `cd backend && ruff check .` fails on `main` with 11 errors: I001 in `app/database.py`, `app/main.py`, `app/routers/health.py`, `migrations/init_db.py`; UP017 in `app/routers/health.py`; B008 ×5, ASYNC230, DTZ003 in `app/routers/resumes.py`. This branch fixes only `app/main.py`'s I001 (it edits that file anyway).
- No other baseline failures: backend pytest 22 passed; frontend 43/43 with lint + tsc clean (all verified 2026-12-11).

**Conventions:**
- snake_case files/functions; full type annotations; stdlib → third-party → local import order (ruff-enforced).
- Router pattern: `APIRouter(prefix="/<domain>", tags=[...])` + local `get_db()` generator, like `app/routers/resumes.py`; register in `app/main.py`.
- Tests: `TestClient(app)` at module scope + autouse fixture doing `Base.metadata.create_all`/`drop_all` on the shared engine, like `tests/test_resumes.py`. No conftest.py, no freezegun (the `_now` dependency + `app.dependency_overrides` handles time).
- No raw SQL, no `except: pass`, no `print()`; ORM `func` expressions only (SECURITY.md).
- Timestamps stay naive `datetime.utcnow` per existing convention (#43 tracks the tz debt); compare tz-aware window edges against naive storage by stripping tzinfo once, in one place.

**Risks / tricky spots:**
- **Merge collision with siblings:** if #95/#96/#107/#109 merge first, their models win — delete this branch's duplicates and adjust imports; field lists here were re-derived from ticket text on 2026-12-11 and may drift from what those tickets actually ship.
- **`avg_days_per_stage` first-transition fallback:** the first transition per application is measured from `Application.created_at`; later ones from the previous `StageChange.changed_at` — order the changes per application before diffing, and don't let a `from`/`to` window accidentally drop the *baseline* timestamp when computing the first delta.
- **Week window:** Monday 00:00 → following Monday 00:00 exclusive on the upper bound; always computed from the injected `_now()`, never the wall clock, in tests.
- **Offer acceptance rate:** denominator is applications that ever passed through `offer` (via `stage_changes`), not applications currently in `offer`; `null` (not 0) when nobody has ever been in `offer`.
- **`job_id` dual resolution (int or title)** is a deliberate compatibility shim for the merged #115 UI; the clean long-term fix is a frontend change, but do not touch frontend files in this PR (open question 2 in the spec).
- **`create_all` will not add indexes** to already-created tables; index backfill on pre-existing DBs is out of scope at M8.
- The fixture's `average_score_per_job.candidates` counts **all** applications for the job including rejected ones (spec D3) — the exact fixture numbers are pinned in Task 2 Step 3; if you change the fixture, recompute every asserted value.

**Out of scope:** frontend changes of any kind; stage-transition validation, interview scheduling and scorecard endpoints (siblings own them); `tests/conftest.py`; #43 ruff/tech debt; Alembic; the 300 ms/1,000-application benchmark; CI; everything else in epic #64.