# Dashboard page (KPI tiles, stage funnel, filters) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the frontend-only `/dashboard` page (Issue #115): four KPI tiles, a recharts stage-funnel bar chart, a jobs table, and job + date-range filters that auto-refetch `GET /api/metrics/overview`.

**Architecture:** A single `DashboardPage` component owns a fetch state machine (`useState` + `useEffect` over a `filters` object) and delegates rendering to four small presentational components. The page uses no React Router APIs (route registration belongs to issue #47); tests mock `GET /api/metrics/overview` with MSW at the network layer.

**Tech Stack:** React 19 + TypeScript + Vite, recharts ^3.x (new dependency), Vitest + @testing-library/react + MSW, jsdom.

**Spec:** `docs/superpowers/specs/2026-12-11-dashboard-page-design.md`

## Global Constraints

- Frontend only: no backend files, no router changes, no `react-router-dom` dependency (spec D2/D8).
- API contract (spec D3): `GET /api/metrics/overview?job_id=&from=&to=`, snake_case JSON; `offer_acceptance_rate` is a 0–1 fraction or `null`; empty params are **omitted** from the query string.
- Empty-state copy (spec D5): funnel shows exactly `No stage data.` and jobs table shows exactly `No jobs.` when their arrays are empty.
- Error copy: the page shows exactly `Failed to load dashboard metrics.` on any non-OK response or network failure.
- Loading copy: the page shows exactly `Loading…` while fetching.
- Tile labels (verbatim): `Open jobs`, `Active candidates`, `Interviews this week`, `Offer acceptance rate`.
- File placement: components in `frontend/src/components/`, page in `frontend/src/pages/`, types in `frontend/src/types/metrics.ts`, tests in `frontend/src/__tests__/`.
- Conventions from `AGENTS.md`: PascalCase component files, named exports for components (`export function X`), `export default` for the page; imports ordered React → third-party → local; all API calls to `/api/*`; `async/await` + `try/catch` in `useEffect`; no `any`.
- Install dependencies only with the project's own commands (`cd frontend && npm install recharts`); never delete or hand-edit `package-lock.json`; if an install dirties tracked files, `git checkout -- <file>` before committing.
- Every task must leave `cd frontend && npm run lint && npx tsc --noEmit && npm test` passing (baseline: all 28 existing tests pass, lint and tsc clean).

## Review Focus

Input classes the spec implies that no single AC pins down — each gets a test in the owning task:

1. **Empty query params** — an unset filter must not send `job_id=`/`from=`/`to=` empty values (some backends 422 on those). → Task 4 test pins the exact request URL.
2. **`offer_acceptance_rate: null`** (no offers yet, per #114) — the tile must show an em dash `—`, not `NaN%`. → Task 3 + Task 4 tests.
3. **Rapid filter changes** — a slow earlier response must not overwrite a newer one (race). → Task 4 test (stale-response guard).
4. **Partial response** (array present but zero counts) — the empty-state placeholders must appear without an error. → Task 2 + Task 4 empty tests.
5. **Network failure vs HTTP 500** — both must reach the same error state, not an unhandled rejection. → Task 4 tests both.

---

### Task 1: Metrics types

**Files:**
- Create: `frontend/src/types/metrics.ts`

**Interfaces:**
- Consumes: nothing.
- Produces: `MetricsOverview`, `MetricsStage`, `AvgDaysPerStage`, `AverageScorePerJob`, `DashboardFilters` — used by every later task.

- [ ] **Step 1: Create the types file**

No test of its own (pure types; `npx tsc --noEmit` is the check). Exact content:

```ts
export interface MetricsStage {
  stage: string
  count: number
}

export interface AvgDaysPerStage {
  stage: string
  avg_days: number | null
}

export interface AverageScorePerJob {
  job_id: number
  job_title: string
  candidates: number
  avg_score: number | null
}

export interface MetricsOverview {
  open_jobs_count: number
  active_candidates_count: number
  interviews_this_week: number
  /** 0–1 fraction, or null when there are no offers. */
  offer_acceptance_rate: number | null
  stages: MetricsStage[]
  avg_days_per_stage: AvgDaysPerStage[]
  average_score_per_job: AverageScorePerJob[]
}

export interface DashboardFilters {
  jobId: string // '' means "All jobs"
  from: string // 'YYYY-MM-DD' or ''
  to: string // 'YYYY-MM-DD' or ''
}
```

- [ ] **Step 2: Verify**

Run: `cd frontend && npx tsc --noEmit`
Expected: exit 0, no output.

- [ ] **Step 3: Commit**

```bash
git add frontend/src/types/metrics.ts
git commit -m "feat: add metrics API TypeScript types for #115"
```

---

### Task 2: Presentational components (KpiTile, StageFunnel, JobsTable)

**Files:**
- Create: `frontend/src/components/KpiTile.tsx`
- Create: `frontend/src/components/StageFunnel.tsx`
- Create: `frontend/src/components/JobsTable.tsx`
- Modify: `frontend/src/test/setup.ts` (append the `ResizeObserver` stub — needed before any recharts render in jsdom)
- Modify: `frontend/package.json` + `frontend/package-lock.json` (via `npm install recharts`, not by hand)
- Test: `frontend/src/__tests__/DashboardComponents.test.tsx`

**Interfaces:**
- Consumes: `MetricsStage`, `AverageScorePerJob` from Task 1.
- Produces (later tasks call these exactly):
  - `export function KpiTile({ label, value }: { label: string; value: string })`
  - `export function StageFunnel({ stages }: { stages: MetricsStage[] })`
  - `export function JobsTable({ jobs }: { jobs: AverageScorePerJob[] })`

- [ ] **Step 1: Install recharts**

Run: `cd frontend && npm install recharts`
Expected: adds `recharts` to `dependencies` in `package.json` (resolves to ^3.11.x) and updates `package-lock.json`. Do not edit either file by hand. If the install reverts/loses other entries, `git checkout -- package.json package-lock.json` and re-run — do not delete the lockfile.

- [ ] **Step 2: Add the jsdom `ResizeObserver` stub**

Append to `frontend/src/test/setup.ts` (keep the existing `import '@testing-library/jest-dom'` line first):

```ts
// jsdom does not implement ResizeObserver; recharts' ResponsiveContainer needs it.
globalThis.ResizeObserver = class {
  observe(): void {}
  unobserve(): void {}
  disconnect(): void {}
} as unknown as typeof ResizeObserver
```

- [ ] **Step 3: Write the failing tests**

Create `frontend/src/__tests__/DashboardComponents.test.tsx` — no MSW needed (pure props):

```tsx
import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { KpiTile } from '../components/KpiTile'
import { StageFunnel } from '../components/StageFunnel'
import { JobsTable } from '../components/JobsTable'

describe('KpiTile', () => {
  it('renders label and value', () => {
    render(<KpiTile label="Open jobs" value="4" />)
    expect(screen.getByText('Open jobs')).toBeInTheDocument()
    expect(screen.getByText('4')).toBeInTheDocument()
  })
})

describe('StageFunnel', () => {
  it('renders a chart region when stages are present', () => {
    render(<StageFunnel stages={[{ stage: 'applied', count: 5 }, { stage: 'screening', count: 3 }]} />)
    expect(screen.getByRole('img', { name: 'Stage funnel' })).toBeInTheDocument()
  })

  it('renders the empty placeholder when stages are empty', () => {
    render(<StageFunnel stages={[]} />)
    expect(screen.getByText('No stage data.')).toBeInTheDocument()
  })
})

describe('JobsTable', () => {
  it('renders a row per job', () => {
    render(
      <JobsTable
        jobs={[{ job_id: 1, job_title: 'Senior Engineer', candidates: 3, avg_score: 4.2 }]}
      />
    )
    expect(screen.getByRole('table')).toBeInTheDocument()
    expect(screen.getByRole('row', { name: /senior engineer/i })).toBeInTheDocument()
    expect(screen.getByRole('cell', { name: '4.2' })).toBeInTheDocument()
  })

  it('renders the empty placeholder when jobs are empty', () => {
    render(<JobsTable jobs={[]} />)
    expect(screen.getByText('No jobs.')).toBeInTheDocument()
  })
})
```

- [ ] **Step 4: Run test to verify it fails**

Run: `cd frontend && npm test src/__tests__/DashboardComponents.test.tsx`
Expected: FAIL — cannot resolve `../components/KpiTile` (module not found).

- [ ] **Step 5: Implement the components**

`KpiTile.tsx` — presentational; renders a `<div>` containing the label (small muted text) and the value (large text). Inline styles only, matching `ResumeList.tsx` conventions.

`StageFunnel.tsx` — when `stages.length === 0` render `<p>No stage data.</p>`; otherwise render a wrapper `<div role="img" aria-label="Stage funnel" style={{ height: 300 }}>` containing a recharts `<ResponsiveContainer width="100%" height="100%">` with `<BarChart data={stages}>`, `<XAxis dataKey="stage" />`, `<YAxis allowDecimals={false} />`, `<Tooltip />`, `<Bar dataKey="count" />`. The `aria-label` gives tests a stable handle instead of recharts SVG internals (spec: test our use of the library, not the library).

`JobsTable.tsx` — when `jobs.length === 0` render `<p>No jobs.</p>`; otherwise a plain `<table>` with header cells `Job`, `Candidates`, `Avg score` and one row per job (`job_title`, `candidates`, `avg_score` — render `avg_score` as-is when a number, `—` when null).

- [ ] **Step 6: Run test to verify it passes**

Run: `cd frontend && npm test src/__tests__/DashboardComponents.test.tsx`
Expected: PASS — 5 tests.

- [ ] **Step 7: Full verification**

Run: `cd frontend && npm run lint && npx tsc --noEmit && npm test`
Expected: lint clean, tsc clean, all tests pass (28 existing + 5 new).

- [ ] **Step 8: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/src/test/setup.ts \
  frontend/src/components/KpiTile.tsx frontend/src/components/StageFunnel.tsx \
  frontend/src/components/JobsTable.tsx frontend/src/__tests__/DashboardComponents.test.tsx
git commit -m "feat: add KpiTile, StageFunnel and JobsTable components for #115"
```

---

### Task 3: MetricsFilters component

**Files:**
- Create: `frontend/src/components/MetricsFilters.tsx`
- Test: `frontend/src/__tests__/DashboardComponents.test.tsx` (append a new `describe` block)

**Interfaces:**
- Consumes: `DashboardFilters` from Task 1.
- Produces: `export function MetricsFilters({ jobs, value, onChange }: { jobs: string[]; value: DashboardFilters; onChange: (next: DashboardFilters) => void })` — a controlled component; Task 4 uses it with the job titles from the current metrics response.

- [ ] **Step 1: Append the failing tests**

Add to `frontend/src/__tests__/DashboardComponents.test.tsx` (import `fireEvent` from `@testing-library/react` and `MetricsFilters` + `DashboardFilters` type):

```tsx
describe('MetricsFilters', () => {
  const value: DashboardFilters = { jobId: '', from: '', to: '' }

  it('renders an All-jobs option plus one option per job title', () => {
    render(<MetricsFilters jobs={['Senior Engineer', 'Product Manager']} value={value} onChange={() => {}} />)
    expect(screen.getByRole('option', { name: 'All jobs' })).toBeInTheDocument()
    expect(screen.getAllByRole('option')).toHaveLength(3)
  })

  it('reports the selected job through onChange', () => {
    const onChange = vi.fn()
    render(<MetricsFilters jobs={['Senior Engineer']} value={value} onChange={onChange} />)
    fireEvent.change(screen.getByLabelText('Job'), { target: { value: 'Senior Engineer' } })
    expect(onChange).toHaveBeenCalledWith({ jobId: 'Senior Engineer', from: '', to: '' })
  })

  it('reports date range changes through onChange', () => {
    const onChange = vi.fn()
    render(<MetricsFilters jobs={[]} value={value} onChange={onChange} />)
    fireEvent.change(screen.getByLabelText('From'), { target: { value: '2026-12-01' } })
    expect(onChange).toHaveBeenCalledWith({ jobId: '', from: '2026-12-01', to: '' })
  })
})
```

(Import `vi` from `vitest`; keep the existing imports.)

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test src/__tests__/DashboardComponents.test.tsx`
Expected: the three new tests FAIL — `../components/MetricsFilters` not found.

- [ ] **Step 3: Implement `MetricsFilters`**

Controlled component:
- `<select aria-label="Job">` — first `<option value="">All jobs</option>`, then one option per entry in `jobs`; `value={value.jobId}`; `onChange` calls `onChange({ ...value, jobId: target.value })`.
- `<input type="date" aria-label="From" />` and `<input type="date" aria-label="To" />` — `value` from `value.from` / `value.to`; each `onChange` spreads `value` and sets that field.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test src/__tests__/DashboardComponents.test.tsx`
Expected: PASS — 8 tests total in the file.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/MetricsFilters.tsx frontend/src/__tests__/DashboardComponents.test.tsx
git commit -m "feat: add MetricsFilters component for #115"
```

---

### Task 4: DashboardPage — fetch state machine, tiles, filters refetch, empty + error states

**Files:**
- Create: `frontend/src/pages/DashboardPage.tsx`
- Test: `frontend/src/__tests__/DashboardPage.test.tsx`

**Interfaces:**
- Consumes: `MetricsOverview`, `DashboardFilters` (Task 1); `KpiTile`, `StageFunnel`, `JobsTable` (Task 2); `MetricsFilters` (Task 3).
- Produces: `export default DashboardPage` — the component issue #47 mounts at `<Route path="/dashboard" element={<DashboardPage />} />`.

- [ ] **Step 1: Write the failing tests**

Create `frontend/src/__tests__/DashboardPage.test.tsx` following the `App.test.tsx` MSW pattern. **No `MemoryRouter` wrapper** — the page uses no router APIs. All assertions use role/label-scoped queries (never bare `getByText` on values that also appear in options or rows — that ambiguity broke the previous run).

Fixture:

```tsx
const fixture = {
  open_jobs_count: 4,
  active_candidates_count: 12,
  interviews_this_week: 3,
  offer_acceptance_rate: 0.667,
  stages: [
    { stage: 'applied', count: 5 },
    { stage: 'screening', count: 3 },
  ],
  avg_days_per_stage: [{ stage: 'applied', avg_days: 2.4 }],
  average_score_per_job: [
    { job_id: 1, job_title: 'Senior Engineer', candidates: 3, avg_score: 4.2 },
  ],
}
```

Test cases (one `it` each, all inside one `describe('DashboardPage', …)`):

1. `shows loading state initially` — slow handler (`await new Promise((r) => setTimeout(r, 50))` before responding); expect `screen.getByText('Loading…')`.
2. `renders KPI tiles, funnel and jobs table from the API` — wait for `screen.getByRole('heading', { level: 1, name: /dashboard/i })` content; expect tiles `Open jobs`/`4`, `Active candidates`/`12`, `Interviews this week`/`3`, `Offer acceptance rate`/`67%`; expect `screen.getByRole('img', { name: 'Stage funnel' })`; expect the table row `/Senior Engineer/` via `within(screen.getByRole('table'))`.
3. `refetches when a filter changes and omits empty params` — handler for `http.get('/api/metrics/overview', …)` pushes `new URL(request.url).searchParams` into an array; render; `await waitFor` first request; then `fireEvent.change` the `Job` select to `'Senior Engineer'`; `await waitFor(() => expect(captured.length).toBe(2))`; expect `captured[1].get('job_id')` to be `'Senior Engineer'`, `captured[1].has('from')` and `captured[1].has('to')` to be `false`, and `captured[0].size` to be `0`.
4. `guards against stale responses` — first request resolves after a 50 ms delay with a fixture showing `open_jobs_count: 99`, second (fired by a filter change) resolves immediately with `open_jobs_count: 4`; assert the tile shows `4`, not `99` (use a request counter in the handler to serve different payloads per call; guard with a monotonically increasing request id captured in the closure of the `useEffect`).
5. `empty state shows zeros and placeholders` — handler returns all-zero counts, `offer_acceptance_rate: null`, empty arrays; expect tiles `0`, `Offer acceptance rate` tile shows `—`, `No stage data.`, `No jobs.`, and no error text (`screen.queryByText(/failed to load/i)` is null).
6. `shows error message on 500` — handler returns `HttpResponse.json({ detail: 'boom' }, { status: 500 })`; expect `screen.getByText('Failed to load dashboard metrics.')` and `queryByRole('img', { name: 'Stage funnel' })` is null.
7. `shows error message on network failure` — handler returns `HttpResponse.error()`; expect the same error text.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test src/__tests__/DashboardPage.test.tsx`
Expected: FAIL — cannot resolve `../pages/DashboardPage`.

- [ ] **Step 3: Implement `DashboardPage`**

State machine in one component:

```ts
const [filters, setFilters] = useState<DashboardFilters>({ jobId: '', from: '', to: '' })
const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading')
const [metrics, setMetrics] = useState<MetricsOverview | null>(null)
```

- `useEffect(() => { … }, [filters])`: build `URLSearchParams`, **append only non-empty** `job_id`/`from`/`to`; `const reqId = ++reqIdRef.current` (useRef counter); `await fetch('/api/metrics/overview' + qs)`; if `!res.ok` throw; parse; **`if (reqId !== reqIdRef.current) return`** before setting state (stale guard, Review Focus #3); on `catch` set `status='error'`.
- Render `<h1>Dashboard</h1>`; then `Loading…` / error `<p style={{ color: 'red' }}>` / ready branch.
- Ready branch: `MetricsFilters` with `jobs={metrics.average_score_per_job.map((j) => j.job_title)}`; a 4-tile grid of `KpiTile`s — values: `String(open_jobs_count)`, `String(active_candidates_count)`, `String(interviews_this_week)`, and `offer_acceptance_rate === null ? '—' : \`${Math.round(rate * 100)}%\``; then `StageFunnel` and `JobsTable`.
- `export default DashboardPage`.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test src/__tests__/DashboardPage.test.tsx`
Expected: PASS — 7 tests.

- [ ] **Step 5: Full verification**

Run: `cd frontend && npm run lint && npx tsc --noEmit && npm test`
Expected: all green — 28 existing + 8 component + 7 page tests = 43 passing, lint and tsc clean.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/pages/DashboardPage.tsx frontend/src/__tests__/DashboardPage.test.tsx
git commit -m "feat: add DashboardPage with KPI tiles, funnel, table and filters for #115"
```

---

### Task 5: Final gate (no new code unless a check fails)

**Files:** none (verification only).

- [ ] **Step 1: Run the repo-level checks**

Run from repo root: `cd frontend && npm run lint && npx tsc --noEmit && npm test`
Expected: all pass. (`make lint` also runs backend `ruff`; no backend files changed, but run it if the tooling is available: `cd backend && ruff check .` — expected clean.)

- [ ] **Step 2: Confirm a clean tree**

Run: `git status --porcelain`
Expected: empty output. If the recharts install dirtied anything unexpected, `git checkout -- <file>`; never regenerate the lockfile.

---

## Handover

**Approach:** Frontend-only `/dashboard` page for #115 — a `DashboardPage` component with a fetch state machine over the assumed `GET /api/metrics/overview` contract (#114), four small components (`KpiTile`, `StageFunnel`, `JobsTable`, `MetricsFilters`), and MSW tests covering happy path, refetch, empty and error. No backend, no React Router: the page has zero router dependencies and issue #47 will register it at `/dashboard` when it merges. Only new dependency: `recharts`.

**Key files:**
- `frontend/src/types/metrics.ts` (new) — API response + filter types.
- `frontend/src/pages/DashboardPage.tsx` (new) — page; `export default`.
- `frontend/src/components/{KpiTile,StageFunnel,JobsTable,MetricsFilters}.tsx` (new).
- `frontend/src/test/setup.ts` (edit) — jsdom `ResizeObserver` stub.
- `frontend/src/__tests__/DashboardComponents.test.tsx`, `frontend/src/__tests__/DashboardPage.test.tsx` (new).
- Spec: `docs/superpowers/specs/2026-12-11-dashboard-page-design.md`.

**Commands:**
- Test (single): `cd frontend && npm test src/__tests__/DashboardPage.test.tsx`
- Test (full): `cd frontend && npm test`
- Lint: `cd frontend && npm run lint`
- Typecheck: `cd frontend && npx tsc --noEmit`
- Install deps: `cd frontend && npm install` (project's own; recharts added via `npm install recharts`)

**Baseline test failures:** none. All 28 existing frontend tests pass, `npm run lint` and `npx tsc --noEmit` are clean on this branch (verified 2026-12-11). Backend `ruff`/`pytest` were not run (this ticket touches no backend code).

**Conventions:** PascalCase component files; named exports for components, `export default` for the page; imports React → third-party → local; inline styles only (no CSS framework); all fetches to `/api/*`; snake_case JSON field names; no `any`; tests use MSW at the network layer (`setupServer`/`resetHandlers` pattern from `App.test.tsx`); role-scoped queries only — never bare `getByText` on strings that appear in both a `<select>` option and a table row (that ambiguity broke the previous run of this ticket).

**Risks / tricky spots:**
- recharts in jsdom: `ResponsiveContainer` needs the `ResizeObserver` stub (Task 2); tests assert via `role="img" aria-label="Stage funnel"`, not SVG internals.
- Filter race: the request-id guard in Task 4 Step 3 is required by test 4; do not drop it.
- Empty query params must be omitted, not sent empty (test 3).
- `offer_acceptance_rate` is 0–1 or `null` per the assumed #114 contract; if the merged #114 PR differs (e.g. percent or different field names), update `src/types/metrics.ts`, the fixtures, and the tile formatting — one small follow-up, flagged in the spec's Open questions.

**Out of scope:** the metrics backend endpoint (#114); React Router / `AppLayout` / navbar / route registration (#47); "Upcoming interviews" list; debounced or Apply-button filters; URL query-string sync; styling beyond inline styles.