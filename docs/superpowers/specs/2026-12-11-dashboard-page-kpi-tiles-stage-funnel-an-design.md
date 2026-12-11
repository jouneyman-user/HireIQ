# Dashboard page — KPI tiles, stage funnel and filters (Issue #115) — final verification design

> Spec for `jouneyman-user/HireIQ#115` — slice of epic #64 (Hiring dashboard).
> Supersedes `docs/superpowers/specs/2026-12-11-dashboard-page-design.md` and
> `docs/superpowers/specs/2026-12-11-dashboard-page-kpi-tiles-stage-funnel-design.md`
> (two earlier planning runs on this branch).
> Plan: `docs/superpowers/plans/2026-12-11-dashboard-page-kpi-tiles-stage-funnel-an-plan.md`.

## Goal

Deliver the frontend-only `/dashboard` page from ticket #115:

1. Four **KPI tiles**: open jobs, active candidates, interviews this week, offer acceptance rate.
2. A **stage-funnel bar chart** built with `recharts`.
3. A **jobs table** (title, candidates, average score).
4. **Job + date-range filters** that refetch `GET /api/metrics/overview` automatically when changed.

Acceptance criteria (ticket): tiles show the API values; the filters refetch; the empty state
shows zeros. Tests: MSW, covering happy path, empty input and error cases (`UNIT_TESTING.md`).

**Current state of this branch: the feature is fully implemented and green.** This run re-verified
every claim in the ticket comment and the two earlier specs by actually running the checks. The
remaining implementation work is a short verification-and-PR-prep plan; no code changes are needed
unless a check unexpectedly fails.

## Context

- Ticket: <https://github.com/jouneyman-user/HireIQ/issues/115>. Blocked by **#114** (metrics
  endpoint) and **#47** (React Router), both **open and unmerged**; neither exists on `main`.
  Both were read via GitHub during this run.
- The branch (`feat/115-dashboard-page-kpi-tiles-stage-funnel-an`) already contains, committed:
  - `frontend/src/types/metrics.ts` — `MetricsOverview`, `MetricsStage`, `AvgDaysPerStage`,
    `AverageScorePerJob`, `DashboardFilters`.
  - `frontend/src/components/{KpiTile,StageFunnel,JobsTable,MetricsFilters}.tsx`.
  - `frontend/src/pages/DashboardPage.tsx` — fetch state machine, auto-refetch on filter change,
    stale-response guard, loading/error/empty UI.
  - `frontend/src/test/setup.ts` — committed jsdom `ResizeObserver` stub for recharts.
  - `frontend/src/__tests__/DashboardPage.test.tsx` (7 tests) and
    `DashboardComponents.test.tsx` (8 tests) — MSW network-layer mocks.
  - `frontend/package.json` — `recharts ^3.11.3` (no `react-router-dom`; routing belongs to #47).
- **The ticket comment is out of date.** It reported: an uncommitted `ResizeObserver` stub, an
  ambiguous `getByText('Senior Engineer')` selector, a missing lockfile entry for recharts, and
  28 pre-existing `React.act is not a function` test failures. **None reproduce** (verified
  2026-12-11, Node 22.24, npm 10.9.9, plain `npm ci` — no `--include=dev` needed):
  - The `ResizeObserver` stub is committed (`git ls-files frontend/src/test/setup.ts` → tracked).
  - `DashboardPage.test.tsx` uses `screen.getByLabelText('Job')` for the select — no ambiguity.
  - `package-lock.json` contains the `recharts` tree (`node_modules/recharts` present; commit
    `8c06aad` synced it). `npm ci` installs cleanly.
  - `npm test` → **43/43 pass** (8 App + 8 DashboardComponents + 7 DashboardPage + … JobRoleForm
    included); no `React.act` failures anywhere.
- Baselines verified in this sandbox on 2026-12-11:
  - Frontend: `npm ci` clean → `npm test` 43/43 pass; `npm run lint` exit 0; `npx tsc --noEmit`
    exit 0. Only noise: recharts logs a benign jsdom warning (`width(0)/height(0)`) and Node
    prints an `EnvHttpProxyAgent` experimental warning — both cosmetic.
  - Backend (unaffected by this ticket, but run for the record): `pytest` → 22 passed (installed
    into `/workspace/.venv` because the sandbox pip is PEP-688 externally-managed).

## Decisions

Each question this run had to answer, the decision, and why.

- **D1 — Is any implementation still needed?**
  No new product code. Write a verification/PR-prep plan that re-runs the checks and documents
  the merge gate.
  *Reason:* all three acceptance criteria are already implemented and pinned by tests; inventing
  changes would violate the one-small-PR rule and the "do not rewrite existing code" constraint
  from the earlier plans.

- **D2 — Do we add `react-router-dom` / register the `/dashboard` route here?**
  No. Route registration (`<Route path="/dashboard" element={<DashboardPage />} />` plus a
  "Dashboard" nav link) happens in **#47**, which owns routing (`src/layouts/AppLayout.tsx`,
  `react-router-dom` v6) and moves the current `App` content to `GeneratePage`.
  *Reason:* #47 explicitly claims those files; adding routing here duplicates its work and
  guarantees merge conflicts. `DashboardPage` uses no router APIs, so it drops into #47's
  router unchanged. (Supersedes the earlier spec D2 which hedged about a `MemoryRouter` test
  wrapper — the committed tests render the page directly with no router, which is strictly
  simpler and correct.)

- **D3 — Does the frontend consume `GET /api/metrics/overview` from #114 rather than building a backend endpoint?**
  Yes — frontend-only, against the assumed snake_case contract in `frontend/src/types/metrics.ts`
  (`open_jobs_count`, `active_candidates_count`, `interviews_this_week`,
  `offer_acceptance_rate` as a 0–1 fraction or `null`, `stages[]`, `avg_days_per_stage[]`,
  `average_score_per_job[]`).
  *Reason:* #114 is the metrics endpoint ticket; #115 is the UI slice. Building the endpoint here
  would duplicate #114. #114's own description (read via GitHub) matches this contract; field
  names must be re-confirmed when #114 actually merges (Open question 1).

- **D4 — Refetch strategy on filter change?**
  Auto-refetch on every filter change via a `useEffect` keyed on the `filters` object, with a
  monotonically increasing `reqId` ref so a slow stale response can never overwrite a newer one.
  Empty filter values are omitted from the query string.
  *Reason:* the ticket says "the filters refetch" — auto-refetch is the smallest reading. The
  stale guard and param omission are pinned by tests. Debounce / Apply button is a follow-up
  (Out of scope).

- **D5 — How to handle `offer_acceptance_rate: null` (no offers yet)?**
  Render the tile value as an em dash `—`; never `NaN%`.
  *Reason:* #114 returns `null` on an empty DB; the empty-state test pins this.

- **D6 — How do tests mock the API?**
  MSW `setupServer` + `HttpResponse.json` at the network layer (per `UNIT_TESTING.md`), wrapped in
  `beforeAll/afterEach/afterAll` with `resetHandlers()`. Queries are role/label-scoped
  (`getByLabelText`, `getByRole`), never bare `getByText` on strings that appear in both a
  `<select>` option and a table row.
  *Reason:* the earlier blocked run's ambiguous-selector defect is gone; this pattern keeps it
  that way and matches `App.test.tsx`.

- **D7 — Dependency installation rules for the implementer?**
  `cd frontend && npm ci` (lockfile exists and is complete). Never delete or hand-edit
  `package-lock.json`. If an install dirties a tracked file, `git checkout -- <file>` before
  committing.
  *Reason:* the lockfile now matches `package.json` (recharts tree present), so `npm ci` is the
  project's locked install and the only command needed.

- **D8 — What about the `App.test.tsx` / `JobRoleForm.test.tsx` baseline the ticket comment mentioned?**
  Ignore it. 43/43 pass in this sandbox; the `React.act is not a function` failures were
  environment-specific to the earlier run and do not reproduce.
  *Reason:* baseline is what actually runs, not what an out-of-date comment claims.

## Approaches considered

1. **Verify-and-PR-prep (chosen).** Treat the branch as complete: a plan whose tasks re-run
   install → test → lint → typecheck, confirm the clean tree, and document the merge gate (#114
   and #47 first) and PR title/body rules. *Trade-off:* near-zero implementation risk; the plan
   is mostly verification.
2. **Re-implement from scratch.** Delete the branch code and rebuild per the older specs.
   *Trade-off:* throws away working, tested code; huge diff; violates the one-small-PR rule.
   Rejected.
3. **Also wire routing/nav here.** Add `react-router-dom` and register `/dashboard`.
   *Trade-off:* contradicts #47's ownership, creates merge conflicts on `App.tsx`/`main.tsx`.
   Rejected.

## Design

No design changes — the committed design is the target. Summary for the record:

- `DashboardPage` (default export, `frontend/src/pages/DashboardPage.tsx`) owns a
  `loading | ready | error` state machine. It fetches `GET /api/metrics/overview` with optional
  `job_id`, `from`, `to` query params (empty values omitted) inside a `useEffect` keyed on
  `filters`, guarded by a `reqIdRef` against stale responses.
- While ready it renders, top to bottom: `MetricsFilters` (job `<select>` from
  `average_score_per_job` job titles + `from`/`to` date inputs), a flex row of four `KpiTile`s
  (`Open jobs`, `Active candidates`, `Interviews this week`,
  `Offer acceptance rate` — acceptance as `NN%` or `—`), `StageFunnel` (recharts `BarChart` inside
  a `role="img" aria-label="Stage funnel"` region; `No stage data.` when empty), and `JobsTable`
  (`No jobs.` when empty).
- Copy strings (verbatim, pinned by tests): `Loading…`,
  `Failed to load dashboard metrics.`, `No stage data.`, `No jobs.`.
- `frontend/src/test/setup.ts` adds a no-op `ResizeObserver` so recharts' `ResponsiveContainer`
  renders deterministically under jsdom.
- No backend files, no router changes, no `react-router-dom` on this branch.

## Testing

All tests exist; the plan's tasks only run them.

- `frontend/src/__tests__/DashboardPage.test.tsx` — 7 MSW tests: initial loading state; happy
  path (tiles + funnel region + table row); refetch on filter change with empty params omitted;
  stale-response guard; empty state (zeros, `—`, placeholders, no error text); HTTP 500; network
  failure (`HttpResponse.error()`).
- `frontend/src/__tests__/DashboardComponents.test.tsx` — 8 tests: `KpiTile`, `StageFunnel`
  (chart region + empty placeholder), `JobsTable` (rows + empty placeholder), `MetricsFilters`
  (options, `onChange` for job and dates).

Commands: `cd frontend && npm test` (43 passing), `cd frontend && npm run lint` (clean),
`cd frontend && npx tsc --noEmit` (exit 0). Baseline failures to expect: **none**.

## Out of scope

- Everything else in epic #64 (upcoming-interviews list, exports, scheduled reports).
- The metrics backend endpoint (#114), its models and DB indexes.
- React Router, `AppLayout`, navbar, `/dashboard` route registration (#47).
- Debounced filters / Apply button; URL query-string sync; pagination.
- Styling beyond inline styles; dark mode; responsiveness polish.
- Fixing the cosmetic recharts `width(0)/height(0)` jsdom console warning.

## Open questions

(For the human reviewer / PR — none blocks implementation.)

1. **#114 contract drift.** When #114 merges, confirm field names, `offer_acceptance_rate`
   0–1 vs percent, and stage ordering against `frontend/src/types/metrics.ts`; update the types
   and MSW fixtures in one small follow-up if different.
2. **Merge order.** #114 and #47 must merge to `main` before this PR can merge; #115's PR may be
   opened (titled `#115: …`, body `Closes #115`) but not merged until then.
3. **Job filter options source.** Currently derived from the metrics response; if a dedicated
   jobs API ships first, prefer that endpoint for the `<select>`.
4. **#47 router file.** Confirm the final router file and whether the navbar gets a "Dashboard"
   link when #47 lands.