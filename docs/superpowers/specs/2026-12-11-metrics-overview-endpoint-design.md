# Metrics overview endpoint — `GET /metrics/overview` (Issue #114)

> Spec for `jouneyman-user/HireIQ#114` — backend slice of epic #64 (Hiring dashboard).
> Plan: `docs/superpowers/plans/2026-12-11-metrics-overview-endpoint-plan.md`.

## Goal

A read-only FastAPI endpoint `GET /metrics/overview?job_id=&from=&to=` that computes
hiring metrics from the database so the dashboard (already shipped in #115) can render them:

1. `open_jobs_count` — number of open jobs
2. `active_candidates_count` — distinct candidates with an active (non-terminal) application
3. `stages` — per-stage application counts
4. `interviews_this_week` — interviews scheduled for the current ISO week (Mon–Sun)
5. `avg_days_per_stage` — average days spent in each stage (from `stage_changes`)
6. `offer_acceptance_rate` — fraction of offers that became hires (0–1, or `null`)
7. `average_score_per_job` — average submitted scorecard score per job

Plus DB indexes on the hot filter/join columns if needed.

Acceptance criteria (from the ticket):

- [ ] The values match a fixture dataset with known answers
- [ ] An empty DB returns zeros
- [ ] The filters apply
- [ ] `make lint` and `make test` pass
- [ ] Tests cover happy path, empty input and error cases (see `UNIT_TESTING.md`)

## Context

- Ticket: <https://github.com/jouneyman-user/HireIQ/issues/114> (epic #64, milestone M8).
- **Hard dependencies #96 and #109 are both still open** (labels `status: blocked`), and
  their own blockers (#95 applications, #107 interviews, #71 sessions, #48 candidates,
  #54/#89 job openings) are open too. On `main` the backend has only three routers —
  `health`, `resumes`, `generate` — and one model, `Resume`. None of
  `JobOpening`, `Candidate`, `Application`, `StageChange`, `Interview`, `Scorecard`
  exists in code yet. This spec therefore **plans against the model contracts published in
  the sibling tickets** (read via GitHub) and treats them as the source of truth; see
  Decisions D1 and Risks.
- **The consumer already exists.** PR #116 merged the dashboard UI into `main`, which
  consumes this endpoint. `frontend/src/types/metrics.ts` and the MSW fixtures in
  `frontend/src/__tests__/DashboardPage.test.tsx` pin the response contract exactly
  (see Design). Matching it is not optional — the frontend breaks if the shape drifts.
- The frontend sends `job_id` as a **string job title** (`MetricsFilters.tsx` sets
  `<option value={title}>`), even though the backend contract says int (D4).
- Existing patterns to copy:
  - Router style: `backend/app/routers/health.py` and `resumes.py` (APIRouter, snake_case
    file, `get_db()` generator, `HTTPException` with structured `detail`).
  - Test style: `backend/tests/test_resumes.py` — `TestClient(app)` at module scope plus an
    autouse `reset_db` fixture that does `Base.metadata.create_all` / `drop_all` against the
    shared engine. There is **no `tests/conftest.py` yet**; do not introduce one (YAGNI).
- Tooling: `make install` (pip + npm), `make migrate`, `make lint` (`ruff check .` +
  ESLint), `make test` (pytest + vitest). Backend tests: `cd backend && pytest`.
- **Baseline verified in this sandbox on 2026-12-11:**
  - `cd backend && pytest` → **22 passed** (1 benign SQLAlchemy `MovedIn20Warning`).
  - `cd frontend && npm ci && npm test` → **43/43 passed**; `npm run lint` exit 0;
    `npx tsc --noEmit` exit 0.
  - `cd backend && ruff check .` → **FAILS on `main` with 11 pre-existing errors**
    (I001 import-sort ×4, UP017, B008 ×5, ASYNC230, DTZ003 — all in existing files:
    `database.py`, `main.py`, `health.py`, `resumes.py`, `init_db.py`; tracked as tech debt
    in #43). `make lint` is therefore red on `main` before this ticket. See D7.

## Decisions

Each question the design had to answer, the decision, and why.

- **D1 — The blocking tickets (#96, #109) are not merged and their models do not exist.
  Build anyway or stop?**
  Build anyway: define the six dependency models in this branch **exactly as their sibling
  tickets specify**, implement the metrics endpoint against them, and structure the code so
  the metrics module is the only consumer.
  *Reason:* the instructions require planning against what dependencies will deliver
  rather than stopping on ambiguity, and the ticket is labelled `status:
  ready-for-agent` — the maintainers expect it to be buildable now. Re-deriving fields from
  the tickets keeps merge conflicts to imports/registration lines only. See Risks.

- **D2 — Response contract.**
  Match the contract already consumed by #115 exactly (snake_case, per
  `frontend/src/types/metrics.ts`):
  ```json
  {
    "open_jobs_count": 4,
    "active_candidates_count": 12,
    "interviews_this_week": 3,
    "offer_acceptance_rate": 0.667,
    "stages": [{ "stage": "applied", "count": 5 }],
    "avg_days_per_stage": [{ "stage": "applied", "avg_days": 2.4 }],
    "average_score_per_job": [
      { "job_id": 1, "job_title": "Senior Engineer", "candidates": 3, "avg_score": 4.2 }
    ]
  }
  ```
  `stages` and `avg_days_per_stage` are ordered by the canonical pipeline
  `applied → screening → interview → offer → hired → rejected` (the frontend renders them
  in the order given). `offer_acceptance_rate` is a 0–1 fraction rounded to 3 decimals,
  `null` when there are no offers; `avg_score`/`avg_days` rounded to 2 decimals,
  `null` when no data.
  *Reason:* #115 is merged and its MSW fixtures are the de-facto integration contract;
  the epic's own bullet list matches these field names.

- **D3 — Metric definitions (hand-computable).**
  - **Open jobs**: `JobOpening` rows with `status = 'open'`. Not filtered by `from`/`to`.
  - **Active candidates**: `COUNT(DISTINCT Application.candidate_id)` where
    `Application.stage IN ('applied','screening','interview','offer')`. `hired` and
    `rejected` are terminal and not active.
  - **Per-stage counts**: all applications grouped by `stage`, including `hired`/`rejected`
    (a funnel shows where everyone is), over the job-filtered set.
  - **Interviews this week**: `Interview` rows with `scheduled_at` inside the current ISO
    week (Monday 00:00 → Sunday 24:00 UTC), any status except `cancelled`. Not filtered by
    the `from`/`to` params (the metric is by definition "this week"); the `job_id` filter
    applies through the interview → application → job chain.
  - **Average days per stage**: from `StageChange` rows — for each transition into a
    stage `X`, days = `StageChange.changed_at − previous changed_at of the same
    application` (for the first recorded change, use `Application.created_at`). Average per
    destination stage over the `from`/`to`-filtered transitions.
  - **Offer acceptance rate**: fraction of applications that ever passed through stage
    `offer` (per `stage_changes`) and are now in stage `hired`, over all applications that
    ever passed through `offer`; `null` when nobody has ever been in `offer`. The epic says
    "hired / offer"; the ever-in-offer denominator is the standard reading and is what the
    fixture tests pin. (Equivalent when offers are either accepted or withdrawn; if an
    application is still sitting in `offer`, it counts in the denominator only.)
  - **Average score per job**: mean of submitted `Scorecard` scores over the job's
    interviews; a scorecard has no scalar score in the #109 model, so the score is
    `mean(non-null ratings[].score)` (1–5) per submitted scorecard, then averaged. A job
    appears in the list even with `avg_score: null` when it has no submitted scorecards.
  - `job_id` filter scopes every metric to one job (counts, stages, avg days, acceptance,
    that job's score row); `from`/`to` (`YYYY-MM-DD`, inclusive) scope the time-based
    metrics (stage-change transitions; both bounds optional and independently settable).
  *Reason:* every definition above is directly derivable from the ticket/epic bullets plus
  the sibling tickets' model specs, and is deliberately simple so the fixture test can
  hand-compute it.

- **D4 — `job_id`: int (contract) with string-title tolerance (reality).**
  The query param is declared `job_id: int | None` per the ticket/contract, but because the
  merged #115 UI sends a job **title**, the endpoint resolves an integer first and, if
  `job_id` is not an integer, falls back to a case-sensitive `JobOpening.title` match.
  An unknown id/title returns `404 {"detail": "Job not found."}` rather than silent zeros
  (error case for UNIT_TESTING).
  *Reason:* smallest change that makes the endpoint work with the shipped UI without
  touching #115's files (out of scope for this backend ticket). Documented as an open
  question for the reviewer — the clean long-term fix is a one-line frontend change to
  send `job_id` numbers, owned by a follow-up, not this PR.

- **D5 — Date semantics for `from`/`to`.**
  Naive-datetime storage everywhere (existing repo convention: `datetime.utcnow`);
  `from`/`to` are interpreted as dates and expanded to `[from 00:00:00, to 23:59:59.999999]`
  inclusive. An invalid (non-ISO) date string is FastAPI's automatic 422.
  *Reason:* consistent with `Resume.uploaded_at` and the rest of the codebase; tz
  conversion is future tech debt (#43 already tracks the utcnow story).

- **D6 — Indexes.**
  Add SQLAlchemy `index=True` on: `Application.job_id`, `Application.stage`,
  `Application.candidate_id`, `StageChange.application_id`, `StageChange.changed_at`,
  `Interview.scheduled_at`, `Interview.application_id`, `Scorecard.interview_id`.
  *Reason:* the epic's 1,000-application/300 ms criterion filters and joins exactly these
  columns; declaring them on the models keeps `make migrate` idempotent (create_all is a
  no-op on an existing DB — note this in the PR, index backfill on pre-existing DBs is out
  of scope at M8).

- **D7 — `ruff check .` fails on `main` (11 errors). Fix them here?**
  No. Make **new/changed files** ruff-clean (including the import-sort I001 in
  `app/main.py`, which this ticket must edit anyway for router registration — fixing that
  one file's imports is part of the change). Do **not** rewrite `resumes.py`,
  `database.py`, `health.py` or `init_db.py` beyond what registration requires. Record the
  pre-existing failures in the plan's Handover so the implementer verifies
  "no new ruff errors" instead of exit 0.
  *Reason:* fixing #43 inside #114 would double the PR's review surface and violate
  "one small PR".

## Approaches considered

1. **Define dependency models locally in this branch, metrics module consumes them
   (chosen).** New files under `backend/app/models/` + one `metrics.py` router/service
   module; sibling tickets will later reconcile. Trade-off: possible rework/duplicate model
   definitions when #95/#96/#107/#109 merge — bounded because each model is small and the
   tickets fully specify them.
2. **Wait for #96/#109 and ship nothing.** Technically "safe" but contradicts the ticket's
   `ready-for-agent` label and the run instructions; leaves #115's merged dashboard
   without an API indefinitely. Rejected.
3. **Put all metric SQL in one big query with raw text-SQL.** Fastest at 1,000 rows but
   violates SECURITY.md ("No raw SQL — use SQLAlchemy ORM") and is unreadable. Rejected;
   ORM `func.count/avg` expressions are used instead.

## Design

### Files

| File | Status | Contents |
|------|--------|----------|
| `backend/app/models/job_opening.py` | new | `JobOpening` (`job_openings`) per #54: id, title, department, location, employment_type, seniority_level, key_skills (JSON), description (Text), status (String; `draft\|open\|on_hold\|closed`), openings_count (Integer ≥1), created_at, updated_at; `index=True` on `status`, `title` |
| `backend/app/models/candidate.py` | new | `Candidate` (`candidates`) per #78: id, full_name, email (unique, nullable), phone, linkedin_url, location, created_at, updated_at |
| `backend/app/models/application.py` | new | `Application` (`applications`) per #95: id, candidate_id FK, job_id FK, stage (String; enum below), rejection_reason (nullable), created_at, updated_at; `UniqueConstraint(candidate_id, job_id)`; `index=True` on job_id, candidate_id, stage |
| `backend/app/models/stage_change.py` | new | `StageChange` (`stage_changes`) per #96: id, application_id FK, from_stage, to_stage, changed_at (default utcnow), note (nullable); `index=True` on application_id, changed_at |
| `backend/app/models/interview.py` | new | `Interview` (`interviews`) per #107: id, application_id FK, session_id (nullable FK — plain Integer, `sessions` table does not exist yet), scheduled_at (DateTime), duration_minutes, interviewers (JSON), format, location_or_link, status (String); `index=True` on application_id, scheduled_at |
| `backend/app/models/scorecard.py` | new | `Scorecard` (`scorecards`) per #109: id, interview_id FK, interviewer, ratings (JSON), overall_recommendation (nullable), summary_notes (nullable), submitted_at (nullable), created_at, updated_at; `index=True` on interview_id |
| `backend/app/routers/metrics.py` | new | `router = APIRouter(prefix="/metrics", tags=["metrics"])`, `GET /overview` implementing the query params, validation and aggregation |
| `backend/app/main.py` | edit | import `metrics` router + `app.include_router(metrics.router)`; fix the file's import order while there (D7) |
| `backend/app/models/__init__.py` | edit (if it re-exports models — keep consistent with `resume`) | nothing required; `migrations/init_db.py` already imports `app.main`, which imports all models — verify |
| `backend/tests/test_metrics.py` | new | route tests with fixture data (see Testing) |

No changes to `migrations/init_db.py` beyond confirming the model-import chain works
(`init_db.py` imports `app.main`; `app.main` will import the metrics router which imports
the models → `create_all` sees all tables). No new requirements.txt entries.

### Endpoint behaviour

`GET /metrics/overview?job_id=&from=&to=`

- Query params (all optional): `job_id: int | None`, `from_: date | None = Query(None, alias="from")`,
  `to_: date | None = Query(None, alias="to")`. FastAPI validates `from`/`to` as ISO dates →
  invalid values return its standard 422.
- `job_id` resolution (D4): integer → `JobOpening.id == job_id`; otherwise match
  `JobOpening.title == job_id`. No match → `404 {"detail": "Job not found."}`.
- Response: the plain dict of the D2 contract (no Pydantic response_model needed at this
  scale; existing routers return ORM objects/dicts directly — matches repo style). Keep a
  small module-level constant for the canonical stage order.
- Computation: a handful of `session.query(...)` aggregate statements (count/group-by),
  all via SQLAlchemy ORM `func` expressions; no loops over rows larger than the stage list.
- Week window for "interviews this week": Monday 00:00 of the current UTC week through
  Sunday end-of-day, computed from `datetime.now(UTC)`; tests use freezegun-free injection —
  instead the service takes an optional `now: datetime` parameter defaulted to
  `datetime.now(UTC)` so tests can pass a fixed instant without new dependencies.
- Empty DB → every count is `0`, `offer_acceptance_rate: null`, `avg_days_per_stage: []`,
  `stages: []`, `average_score_per_job: []` (zeros, not errors — the frontend renders
  these as `0` / `—`).

### Stage vocabulary (shared constant)

```python
STAGES = ["applied", "screening", "interview", "offer", "hired", "rejected"]
ACTIVE_STAGES = ["applied", "screening", "interview", "offer"]
```

Defined once in `app/routers/metrics.py` (or a tiny `app/metrics.py` helper if the router
gets crowded). Sibling tickets own stage-transition validation rules (#96); this ticket
only reads stage values, never enforces transitions.

## Testing

Single new test file `backend/tests/test_metrics.py`, following the
`test_resumes.py` pattern: module-level `client = TestClient(app)` plus an autouse fixture
that seeds a **hand-computed fixture dataset** through the ORM and drops all tables after.

Fixture dataset (full hand-computed version lives in the plan's Task 2; numbers chosen so
every metric is hand-verifiable):

- 2 jobs: `Senior Engineer` (status `open`), `Data Analyst` (status `closed`) →
  `open_jobs_count == 1`
- 6 candidates with applications: applied, screening, interview, hired, rejected (job B),
  offer → active = 4 (applied+screening+interview+offer; `hired` is terminal);
  stages = {applied:1, screening:1, interview:1, offer:1, hired:1, rejected:1}
- Stage changes with fixed timestamps straddling a `from`/`to` window so the filter
  demonstrably changes `avg_days_per_stage`
- 3 interviews: one inside the current week, one outside, one cancelled inside the week →
  `interviews_this_week == 1`
- 2 submitted scorecards with ratings → the job with them shows the hand-computed mean
  `avg_score`; the job without scorecards shows `avg_score: null`
- Offer acceptance: 2 applications ever passed through `offer`, 1 of them now hired →
  rate = 0.5

Test cases (per UNIT_TESTING.md — happy, empty, error, boundary):

1. **Happy path** — full fixture: every field equals the hand-computed value (exact
   equality on counts; `pytest.approx` on floats).
2. **Empty DB** — no rows at all → zeros, `offer_acceptance_rate is None`, empty lists,
   HTTP 200.
3. **`job_id` (int) filter** — scoping changes counts/stages/acceptance/score rows.
4. **`job_id` (title) filter** — same result as the int id for the same job (D4).
5. **Unknown job** — `job_id=999` (or a nonsense title) → 404 with structured detail.
6. **`from`/`to` filter** — transitions outside the window are excluded from
   `avg_days_per_stage`; `from` alone and both bounds together each tested.
7. **Invalid date** — `from=not-a-date` → 422.
8. **Response shape** — keys exactly match the D2 contract (guards the #115 integration).

Commands:

```
cd backend && pytest                       # new + existing tests green (was 22 passed)
cd backend && ruff check app/routers/metrics.py app/models/*.py tests/test_metrics.py   # clean
cd backend && ruff check .                 # only the pre-existing errors remain (main.py fixed)
```

## Out of scope

- Everything else in epic #64 (dashboard UI, "upcoming interviews" list, exports) — shipped
  or covered by siblings (#115 merged).
- Stage-transition validation, interview scheduling, scorecard draft/submit endpoints —
  owned by #96/#107/#109; this ticket only defines the models if/where absent and reads them.
- A `tests/conftest.py` refactor, fixing #43's ruff debt, tz-aware storage, CI.
- Changing the frontend to send numeric `job_id` (D4 follow-up) or any `frontend/` file.
- Alembic; the 300 ms/1,000-application benchmark beyond declaring indexes (D6).

## Open questions

(For the human reviewer / PR — none of these block implementation.)

1. **Dependency reconciliation.** If #95/#96/#107/#109 merge before #114, their model
   definitions win; this branch's copies of the six models must be dropped in favour of
   theirs (field lists were re-derived from the tickets on 2026-12-11 — check for drift).
2. **`job_id` int-vs-title (D4).** The frontend sends titles. Confirm the dual-resolution
   fallback is acceptable, or land the one-line frontend fix as a follow-up and drop the
   string branch here.
3. **Offer-acceptance denominator** (ever-in-offer vs currently-in-offer) and whether
   `hired`/`rejected` applications belong in `stages` counts — both are judgement calls
   resolved in D3; easy to flip after review since the fixture tests pin current values.
4. **Index backfill** on already-created databases (create_all won't add indexes to an
   existing table). Acceptable at M8 with local SQLite?
5. **Pre-existing `ruff` failures** (#43) make `make lint` red on `main`; reviewers should
   expect the same 11 errors (minus the fixed `main.py` ones) after this PR.