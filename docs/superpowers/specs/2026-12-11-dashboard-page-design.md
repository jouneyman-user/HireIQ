# Dashboard page — KPI tiles, stage funnel and filters (Issue #115)

> Spec for `jouneyman-user/HireIQ#115` — slice of epic #64 (Hiring dashboard).
> Plan: `docs/superpowers/plans/2026-12-11-dashboard-page-implementation-plan.md`.

## Goal

A frontend-only `/dashboard` page that shows hiring health at a glance:

1. Four **KPI tiles**: open jobs, active candidates, interviews this week, offer acceptance rate.
2. A **stage-funnel bar chart** built with `recharts`.
3. A **jobs table** (title, candidates, average score).
4. **Job + date-range filters** that refetch the metrics automatically when changed.

Acceptance criteria (from the ticket):

- The tiles show the API values.
- The filters refetch.
- The empty state shows zeros.

Tests: MSW (network-layer mocks), covering happy path, empty input and error cases per
`UNIT_TESTING.md`.

## Context

- Ticket: <https://github.com/jouneyman-user/HireIQ/issues/115> (epic #64).
- **Blocker #114** (`GET /metrics/overview?job_id=&from=&to=`) is **open and unmerged**. It
  defines the response contract; this ticket plans against it.
- **Blocker #47** (React Router + shared layout) is **open and unmerged**. It owns the
  `react-router-dom` dependency, `src/layouts/AppLayout.tsx`, and the `/dashboard` route.
- Neither exists on `main`. `main` has no `src/pages/` directory, no `src/types/` directory,
  no `react-router-dom`, and no `recharts` (verified in this repo).
- Current frontend: React 19 + TypeScript + Vite 8, tests via Vitest + jsdom +
  @testing-library/react + MSW (`frontend/src/test/setup.ts` is wired in `vite.config.ts`).
- Existing patterns to copy: `App.tsx` (fetch-in-`useEffect` + `useState`, error shown as
  red text), `ResumeList.tsx` (plain table, empty-state `<p>`), `App.test.tsx`
  (MSW `setupServer` + `HttpResponse.json`), `JobRoleForm.tsx` (controlled `<select>`).
- Backend today has only `health`, `resumes`, `generate` routers — no metrics router, no
  Job/Application/Interview/Scorecard models yet (they arrive with #89/#95/#107/#109).
- The earlier blocked run on this branch (ticket comment) described work that was **never
  committed** (working tree is clean vs `main`). Its two known defects are addressed below
  (see Decisions D6 and D7).

## Decisions

Each question the design had to answer, the decision, and why.

- **D1 — Where does the data come from?**
  Frontend consumes the assumed `GET /api/metrics/overview` contract from #114; no backend
  endpoint is built here.
  *Reason:* the ticket says "Blocked by #114" — #114 is the metrics endpoint; #115 is the UI
  slice only. Building a backend endpoint here would duplicate #114 and break the
  one-small-PR rule.

- **D2 — How is `/dashboard` routed?**
  `DashboardPage.tsx` is exported and consumes hooks only; this branch does **not** add
  React Router or register a route. Route registration
  (`<Route path="/dashboard" element={<DashboardPage />} />`) happens in #47 when it merges.
  *Reason:* #47 owns routing (`src/layouts/AppLayout.tsx` + routes) and the `react-router-dom`
  dependency. Adding routing here would duplicate #47's work and create merge conflicts on
  `App.tsx`/`main.tsx`. The page component is router-independent (no `useParams`, no
  `<Link>`), so it drops into #47's router unchanged.

- **D3 — Exact `GET /metrics/overview` contract?**
  Assume snake_case JSON (matches the existing FastAPI/SQLAlchemy serialization in
  `resumes.py`):
  ```json
  {
    "open_jobs_count": 4,
    "active_candidates_count": 12,
    "interviews_this_week": 3,
    "offer_acceptance_rate": 0.667,
    "stages": [
      { "stage": "applied", "count": 5 },
      { "stage": "screening", "count": 3 }
    ],
    "avg_days_per_stage": [
      { "stage": "applied", "avg_days": 2.4 }
    ],
    "average_score_per_job": [
      { "job_id": 1, "job_title": "Senior Engineer", "candidates": 3, "avg_score": 4.2 }
    ]
  }
  ```
  `offer_acceptance_rate` is a **0–1 fraction** (`null` when no offers), rendered as a
  percentage in the UI. Query params: `job_id` (optional int), `from`/`to` (optional
  ISO dates `YYYY-MM-DD`).
  *Reason:* matches #114's bullet list and the repo's existing snake_case API style; the
  0–1 convention mirrors HTTP-standard fraction fields. Marked as an open question because
  #114's PR will be the source of truth.

- **D4 — Filters: how and when do they refetch?**
  One `useEffect` on `[filters]` re-fetches whenever a filter changes (job select or date
  inputs). No debounce, no submit button.
  *Reason:* ticket says "the filters refetch" — the simplest behavior that satisfies it.
  Debounce is premature (YAGNI); date inputs fire `onChange` on every keystroke but recharts
  tests and local dev tolerate a few extra requests; a reviewer can ask for debounce later
  as a one-line change.

- **D5 — Empty state?**
  When the API returns all-zero counts and empty arrays, tiles show `0`, the funnel renders
  the "No stage data" placeholder, and the jobs table renders "No jobs" — the page must not
  crash and must not show an error.
  *Reason:* ticket AC "The empty state shows zeros"; #114 guarantees an empty DB returns
  zeros.

- **D6 — jsdom `ResizeObserver` (the previous run's blocker).**
  `recharts`' `ResponsiveContainer` measures its container with `ResizeObserver`, which jsdom
  does not implement. Without a stub the chart never renders and tests hang/fail. A small
  no-op-ish `ResizeObserver` stub is added to `frontend/src/test/setup.ts` (committed this
  time), sized so recharts renders at a deterministic width.
  *Reason:* standard, documented workaround for recharts + Vitest/jsdom; keeps the production
  code untouched.

- **D7 — Ambiguous test selector.**
  The previous run failed because `getByText('Senior Engineer')` matched both the `<option>`
  in the job filter and a table row. All new tests use role- or heading-scoped queries
  (`getByRole('option', …)`, `getAllByText`, `within(table)`) so selectors are unique.
  *Reason:* brittle selectors are the failure mode; role scoping is the testing-library idiom.

- **D8 — Dependencies.**
  Add `recharts` (^3.x) to `dependencies`. Do **not** add `react-router-dom`: the page needs
  no router APIs (D2), and #47 will add it with its own pin. The lockfile is updated by a
  plain `npm install` (which the project's own `make install` runs); lockfiles are never
  deleted or regenerated by hand.
  *Reason:* smallest dependency surface that makes the ticket buildable and testable; avoids
  a version pin conflict with #47's `react-router-dom` v6 (the ticket for #47 specifies v6).

- **D9 — Component split.**
  `DashboardPage.tsx` (state + fetching + layout) plus `KpiTile.tsx`, `StageFunnel.tsx`,
  `JobsTable.tsx`, `MetricsFilters.tsx` under `src/components/`, and a new
  `src/types/metrics.ts`.
  *Reason:* matches `AGENTS.md`'s "Add a new React component" playbook and the existing
  `App.tsx` + small-components pattern; keeps each component testable in isolation.

- **D10 — React 19 `React.act` polyfill.**
  The previous run claimed `React.act is not a function` failures in `App.test.tsx` /
  `JobRoleForm.test.tsx`. **Re-verified in this sandbox: all 28 existing tests pass with no
  polyfill** (`npm test`, React 19.2.6). No polyfill is added.
  *Reason:* the baseline is green; adding an unused polyfill would be noise. If CI shows the
  failure, it is environment-specific and out of scope for #115.

## Approaches considered

1. **Frontend-only page + MSW tests, no routing changes, no backend** (chosen).
   Smallest slice that satisfies the ticket; consumes #114's assumed contract; drops into
   #47's router later. Trade-off: cannot be visited at `/dashboard` in a browser until #47
   merges (acceptable — #115 is formally blocked by #114 and #47 anyway).

2. **Collapsible dashboard section inside `App.tsx` (no route).**
   Avoids the #47 dependency entirely, but contradicts the ticket's explicit `/dashboard`
   URL requirement and duplicates layout work #47 owns. Rejected.

3. **Build the metrics endpoint too (full epic slice).**
   Violates "Blocked by #114" (that is #114's job), the one-small-PR rule, and the epic's
   sub-issue split. Rejected.

## Design

### Data flow

```
DashboardPage (fetch state machine)
  filters: { jobId: string, from: string, to: string }   // '' = not set
  useEffect([filters]) → GET /api/metrics/overview?job_id&from&to (omit empty params)
    guarded by a monotonically increasing request id (stale responses are discarded)
  status: 'loading' | 'ready' | 'error'
  metrics: MetricsOverview | null

  <h1>Dashboard</h1>
  <MetricsFilters jobs={jobOptions} value={filters} onChange={setFilters} />
  status === 'loading' → <p>Loading…</p>
  status === 'error'   → <p style={{color:'red'}}>{message}</p>
  status === 'ready'   →
    KPI tiles (grid of 4 × <KpiTile label value />)
    <StageFunnel stages={metrics.stages} />
    <JobsTable jobs={metrics.average_score_per_job} />
```

Job filter options come from `metrics.average_score_per_job[].job_title` of the
**unfiltered** load? No — simplest: build options from the current response's
`average_score_per_job` list; the select defaults to "All jobs" (`value: ''`). (If #47 or
#91 later exposes a jobs list endpoint, the select can switch sources — open question.)

### Files

| File | Status | Contents |
|------|--------|----------|
| `frontend/src/types/metrics.ts` | new | `MetricsOverview`, `MetricsStage`, `AvgDaysPerStage`, `AverageScorePerJob`, `DashboardFilters` (all interfaces, snake_case fields per D3) |
| `frontend/src/components/KpiTile.tsx` | new | presentational: `label: string`, `value: string \| number`; renders `<div>` with label + value |
| `frontend/src/components/StageFunnel.tsx` | new | `BarChart` from recharts over `stages`; renders `<p>No stage data.</p>` when `stages` is empty |
| `frontend/src/components/JobsTable.tsx` | new | table of `job_title` / `candidates` / `avg_score`; `<p>No jobs.</p>` when empty |
| `frontend/src/components/MetricsFilters.tsx` | new | `<select>` (All jobs + titles) + `from`/`to` `<input type="date">`; controlled, calls `onChange(DashboardFilters)` |
| `frontend/src/pages/DashboardPage.tsx` | new | fetch state machine + layout; `export default DashboardPage` |
| `frontend/src/test/setup.ts` | edit | add jsdom `ResizeObserver` stub (D6) |
| `frontend/src/__tests__/DashboardPage.test.tsx` | new | MSW tests (see Testing) |
| `frontend/package.json` / `package-lock.json` | edit | add `recharts ^3.11.3` via `npm install recharts` |

`DashboardPage.tsx` goes in `src/pages/` even though no router exists yet — it pre-creates
the directory #47 will populate (`src/pages/GeneratePage.tsx` in #47's description).

### recharts notes

- `ResponsiveContainer` + `BarChart` with `XAxis dataKey="stage"`, `YAxis allowDecimals={false}`, `Bar dataKey="count"`.
- Give the container a fixed height via `style={{ height: 300 }}` on the wrapper div and
  `width="100%"` on the `ResponsiveContainer`, so the stub (D6) yields a deterministic size.
- In tests, assert on the chart section's heading/`No stage data` placeholder rather than
  recharts SVG internals (recharts renders nothing meaningful in jsdom without measurement;
  "What Not to Test" in `UNIT_TESTING.md`: test our code's use of the library, not the
  library itself).

## Testing

Single MSW test file `frontend/src/__tests__/DashboardPage.test.tsx`, following the
`App.test.tsx` pattern (`setupServer` in `beforeAll`, `resetHandlers` in `afterEach`,
`close` in `afterAll`). No router wrapper needed (page uses no router APIs).

Cases:

1. **Happy path** — MSW returns the full fixture; assert the four tile labels/values
   (`Open jobs → 4`, etc.), the funnel section renders (heading or chart container), and the
   jobs table shows a job row.
2. **Refetch on filter change** — render, wait for first response, then `fireEvent.change`
   the job select; assert a second request arrives with `job_id` (capture via a request
   listener or `onNoMatch`/handler counter) and the page re-renders.
3. **Refetch race** — a stale (slower) response must not overwrite a newer one (request-id guard).
4. **Empty state** — MSW returns all zeros / `offer_acceptance_rate: null` / empty arrays;
   tiles show `0` (acceptance tile shows `—`), "No stage data." and "No jobs." appear, no
   error text.
5. **Error state** — MSW returns 500 **and** a separate test with `HttpResponse.error()`;
   page shows the red error message "Failed to load dashboard metrics.", chart absent.
6. **Loading state** — slow response shows "Loading…".

Test commands:

```
cd frontend && npm test src/__tests__/DashboardPage.test.tsx   # new tests
cd frontend && npm test                                        # full suite stays green
cd frontend && npm run lint && npx tsc --noEmit                # clean
```

## Out of scope

- Everything else in epic #64: "Upcoming interviews" list, exports, scheduled reports.
- The metrics backend endpoint (#114) and its DB models/indexes.
- React Router, `AppLayout`, navbar, footer, the `/dashboard` route registration (#47).
- Debounced filter input, URL query-string sync for filters, pagination.
- Styling beyond the existing inline-style conventions; dark mode; responsiveness polish.

## Open questions

(For the human reviewer / PR — none of these block implementation.)

1. **Final #114 contract.** Field names, `offer_acceptance_rate` 0–1 vs percent, stage
   ordering, and whether `average_score_per_job` is the jobs-table source must be checked
   against the merged #114 PR; update `src/types/metrics.ts` + fixtures if different.
2. **Job filter options source.** This spec derives the `<select>` options from the metrics
   response itself. If #91 (jobs list page) or #47 ships a jobs API first, prefer that.
3. **Filter refetch strategy.** Auto-refetch on every change is the smallest reading of "the
   filters refetch"; if reviewers want debouncing or an explicit Apply button, that is a
   small follow-up change in `DashboardPage.tsx`/`MetricsFilters.tsx`.
4. **`/dashboard` route + "Dashboard" nav link** land via #47; confirm the final router file
   and whether the navbar link is wanted.