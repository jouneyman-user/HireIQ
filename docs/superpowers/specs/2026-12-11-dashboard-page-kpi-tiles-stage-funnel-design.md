# Dashboard page — KPI tiles, stage funnel and filters (Issue #115) — refreshed design

> Spec for `jouneyman-user/HireIQ#115` — slice of epic #64 (Hiring dashboard).
> Supersedes `docs/superpowers/specs/2026-12-11-dashboard-page-design.md` (earlier run on this
> branch). Plan: `docs/superpowers/plans/2026-12-11-dashboard-page-kpi-tiles-stage-funnel-plan.md`.

## Goal

A frontend-only `/dashboard` page that shows hiring health at a glance:

1. Four **KPI tiles**: open jobs, active candidates, interviews this week, offer acceptance rate.
2. A **stage-funnel bar chart** built with `recharts`.
3. A **jobs table** (title, candidates, average score).
4. **Job + date-range filters** that refetch the metrics automatically when changed.

Acceptance criteria (ticket): tiles show the API values; the filters refetch; the empty state
shows zeros. Tests: MSW, covering happy path, empty input and error cases (`UNIT_TESTING.md`).

## Context

- Ticket: <https://github.com/jouneyman-user/HireIQ/issues/115>. **Blocked by #114 and #47**,
  both still open and unmerged; neither exists on `main`.
- **This branch already contains most of the implementation** (commits `92d7c5c`..`3ef2320`):
  `frontend/src/types/metrics.ts`, `frontend/src/components/{KpiTile,StageFunnel,JobsTable,MetricsFilters}.tsx`,
  `frontend/src/pages/DashboardPage.tsx`, the `ResizeObserver` stub in
  `frontend/src/test/setup.ts`, `recharts ^3.11.3` in `package.json`, and both MSW test files.
  The ticket comment's warning that this work was "never committed" is **out of date** — the
  working tree is clean vs `main` only in the sense that all these files *are* the branch diff.
- **Verified in this sandbox (2026-12-11, Node 22.24, after `npm install --include=dev`):**
  - `npm test` → **43/43 pass** (8 App + 3 JobRoleForm + 8 DashboardComponents + 7 DashboardPage).
    The `React.act is not a function` failures the previous run reported do **not** reproduce.
  - `npx tsc --noEmit` → clean (exit 0).
  - `npm run lint` → **1 error**: unused import `waitFor` in
    `frontend/src/__tests__/DashboardComponents.test.tsx:1`. This is the only defect left.
  - recharts logs a benign jsdom warning (`The width(0) and height(0) of chart should be
    greater than 0`) because jsdom reports zero-size containers; tests assert via the
    `role="img" aria-label="Stage funnel"` handle, not SVG internals, so this is cosmetic.
  - **Lockfile gap:** `package.json` declares `recharts ^3.11.3` but the committed
    `package-lock.json` has zero `recharts` entries (`grep -c recharts package-lock.json` → 0)
    — an earlier commit added the dependency without syncing the lockfile. A fresh `npm ci`
    would therefore not install recharts. Plan Task 2 regenerates the lockfile with the
    project's own `npm install`.
- Blockers read via GitHub: **#114** (open) defines `GET /metrics/overview?job_id=&from=&to=`
  returning open jobs / active candidates / per-stage counts / interviews this week / avg days
  per stage / offer acceptance rate / average score per job. **#47** (open) adds
  `react-router-dom` **v6**, `src/layouts/AppLayout.tsx`, and the `/dashboard` route.

## Decisions

Each question answered autonomously, with the reason.

- **D1 — Start fresh or build on the branch?**
  Build on the branch. *Reason:* the committed code matches the ticket, tests pass, tsc is
  clean; rewriting would churn history for no gain. The remaining work is the single lint fix
  plus verification (see plan).

- **D2 — Where does the data come from?**
  Frontend consumes the assumed `GET /api/metrics/overview` contract from #114; no backend
  endpoint is built here. *Reason:* the ticket says "Blocked by #114"; building the endpoint
  would duplicate #114 and break the one-small-PR rule.

- **D3 — How is `/dashboard` routed?**
  `DashboardPage.tsx` is exported with **no router APIs** (verified: no `react-router-dom`
  import anywhere under `frontend/src`); this branch does not add routing or the dependency.
  Route registration (`<Route path="/dashboard" element={<DashboardPage />} />`) lands in #47.
  *Reason:* #47 owns routing and pins `react-router-dom` v6 itself; adding it here risks a pin
  conflict and duplicate work. The page drops into #47's router unchanged.

- **D4 — Exact `GET /metrics/overview` contract?**
  Assume snake_case JSON (matches the FastAPI style in `backend/app/routers/`):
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
  `offer_acceptance_rate` is a **0–1 fraction or `null`** (rendered as `67%` / `—`); query
  params `job_id`, `from`, `to` are optional and **omitted when empty**. Types live in
  `frontend/src/types/metrics.ts`. *Reason:* matches #114's bullet list and the repo's
  snake_case API style; #114's PR is the source of truth — flagged as an open question.

- **D5 — Filters: how and when do they refetch?**
  One `useEffect` on `[filters]` refetches on every change; no debounce, no Apply button.
  *Reason:* simplest behavior satisfying "the filters refetch"; debounce is YAGNI and a
  one-line follow-up if reviewers want it.

- **D6 — jsdom `ResizeObserver` stub.**
  Keep the stub in `frontend/src/test/setup.ts` (committed). *Reason:* recharts'
  `ResponsiveContainer` needs it; verified working — the previous run's "uncommitted stub /
  chart render not verified" blocker is resolved (chart renders, tests pass).

- **D7 — The lint failure.**
  Remove the unused `waitFor` import from `DashboardComponents.test.tsx` (do not add a fake
  usage). *Reason:* `@typescript-eslint/no-unused-vars` error; the import is genuinely unused
  in that file (the MSW page tests have their own imports). Smallest, safest fix.

- **D8 — Dependencies.**
  Keep `recharts ^3.11.3` in `dependencies`. Do **not** add `react-router-dom`.
  *Reason:* smallest dependency surface; #47 adds its own pin. **Known trap:** the branch's
  `package-lock.json` does **not** yet contain the `recharts` tree (see Open questions /
  plan Task 2) — regenerate it by running `cd frontend && npm install` (the project's own
  install command; do not hand-edit or delete the lockfile) and commit the lockfile change.

- **D9 — `React.act` polyfill.**
  Not added. *Reason:* re-verified here — all pre-existing tests pass with React 19.2.6 and
  `@testing-library/react` 16.3.0; the previous run's baseline failures do not reproduce in
  this environment, so a polyfill would be noise.

- **D10 — Component split & placement.**
  Page in `src/pages/` (directory #47 will also populate), components in `src/components/`,
  types in `src/types/metrics.ts`, tests in `src/__tests__/`. *Reason:* matches the
  `AGENTS.md` playbook and what the branch already does; no reason to move files.

## Approaches considered

1. **Finish the branch: lint fix + lockfile sync + verification, no rewrites** (chosen).
   Smallest change that makes the ticket shippable; preserves reviewed history.
   Trade-off: the implementer must trust the existing code (mitigated by the passing suite).

2. **Delete the branch's code and re-implement from a fresh plan.**
   Clean-room, but wastes working, tested code and creates churn. Rejected.

3. **Fold the metrics backend endpoint or #47 routing in too.**
   Violates "Blocked by #114/#47" and the one-small-PR rule. Rejected.

## Design

### Data flow (as implemented)

```
DashboardPage (fetch state machine, src/pages/DashboardPage.tsx)
  filters: DashboardFilters { jobId, from, to }   // '' = not set
  useEffect([filters]) → GET /api/metrics/overview?job_id&from&to (empty params omitted)
    guarded by reqIdRef (monotonic counter; stale responses are discarded)
  status: 'loading' | 'ready' | 'error'
  metrics: MetricsOverview | null

  <main><h1>Dashboard</h1>
    <MetricsFilters jobs={titles} value={filters} onChange={setFilters} />
    loading → <p>Loading…</p>
    error   → <p style={{color:'red'}}>Failed to load dashboard metrics.</p>
    ready   → 4 × <KpiTile> (acceptance: `${Math.round(rate*100)}%` or '—')
              <StageFunnel stages>   → recharts BarChart in <div role="img" aria-label="Stage funnel">
                                       or <p>No stage data.</p>
              <JobsTable jobs>       → table or <p>No jobs.</p>
```

Job-filter options come from the current response's `average_score_per_job[].job_title`.

### Files (all already exist on this branch unless noted)

| File | Status | Role |
|------|--------|------|
| `frontend/src/types/metrics.ts` | exists | response + filter interfaces (snake_case per D4) |
| `frontend/src/components/KpiTile.tsx` | exists | presentational label/value tile |
| `frontend/src/components/StageFunnel.tsx` | exists | recharts `BarChart` + empty placeholder |
| `frontend/src/components/JobsTable.tsx` | exists | jobs table + empty placeholder |
| `frontend/src/components/MetricsFilters.tsx` | exists | controlled job select + from/to date inputs |
| `frontend/src/pages/DashboardPage.tsx` | exists | fetch state machine + layout; `export default` |
| `frontend/src/test/setup.ts` | exists | jest-dom + `ResizeObserver` stub |
| `frontend/src/__tests__/DashboardPage.test.tsx` | exists (edit in Task 3 if needed) | 7 MSW tests |
| `frontend/src/__tests__/DashboardComponents.test.tsx` | exists (**edit** — Task 1) | remove unused `waitFor` import |
| `frontend/package-lock.json` | exists (**regenerate** — Task 2) | add the `recharts` dependency tree via `npm install` |

## Testing

MSW at the network layer (`setupServer`/`resetHandlers` pattern from `App.test.tsx`), no router
wrapper. Existing coverage (keep all of it):

1. Loading state ("Loading…" with a slow handler).
2. Happy path — tiles 4/12/3/67%, funnel `role="img"`, table row.
3. Refetch on filter change — second request carries `job_id`, omits empty params, first
   request has an empty query string.
4. Stale-response race — slow first response (99) must not overwrite the newer one (4).
5. Empty state — zeros, `—` for null acceptance, "No stage data.", "No jobs.", no error text.
6. HTTP 500 — "Failed to load dashboard metrics.", no funnel.
7. Network failure (`HttpResponse.error()`) — same error text.

New tests: **none** — the defect is a lint error, not a behavior gap. Task 1 changes an import
line only; the suite must stay at 43 passing.

Commands:

```
cd frontend && npm test                                          # 43 passing, whole suite
cd frontend && npm run lint                                       # must be clean after Task 1
cd frontend && npx tsc --noEmit                                   # clean
```

## Out of scope

- Everything else in epic #64 (upcoming-interviews list, exports, scheduled reports).
- The metrics backend endpoint (#114) and its models/indexes.
- React Router, `AppLayout`, navbar, the `/dashboard` route registration (#47).
- Debounced filters / Apply button, URL query-string sync, pagination.
- Styling beyond inline styles; dark mode; responsiveness polish.
- Fixing the recharts jsdom width/height console warning (cosmetic only).

## Open questions

(For the human reviewer / PR — none block implementation.)

1. **#114 contract drift.** When #114 merges, confirm field names, `offer_acceptance_rate`
   0–1 vs percent, and stage ordering against `frontend/src/types/metrics.ts`; update types +
   MSW fixtures if different.
2. **Lockfile regeneration.** The branch added `recharts` to `package.json` but the committed
   `package-lock.json` lacks its tree; Task 2 runs the project's `npm install` to regenerate.
   Reviewers should see the lockfile diff contains only recharts-related packages
   (`@reduxjs/toolkit`, `immer`, `redux`, `redux-thunk`, `reselect`, etc.).
3. **Job filter options source.** Derived from the metrics response; if #47/#91 ship a jobs
   API first, prefer that.
4. **Refetch strategy.** Auto-refetch on every change is the smallest reading of "the filters
   refetch"; debounce/Apply is a small follow-up if wanted.
5. **`/dashboard` route + "Dashboard" nav link** land via #47; confirm the final router file.