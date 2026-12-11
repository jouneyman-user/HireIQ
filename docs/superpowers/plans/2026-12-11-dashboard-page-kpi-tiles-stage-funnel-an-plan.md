# Dashboard page (KPI tiles, stage funnel, filters) Implementation Plan — final verification pass (Issue #115)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Confirm Issue #115 is complete on this branch by running the project's own install/test/lint/typecheck gate, and record the result — the page, components, types, test setup and MSW tests are already committed and passing; **no product code changes are expected**.

**Architecture:** `DashboardPage` (fetch state machine over `GET /api/metrics/overview`, stale-response guarded, empty params omitted) delegates rendering to `KpiTile`, `StageFunnel` (recharts), `JobsTable` and `MetricsFilters`. No React Router (routing belongs to #47). Tests mock the API with MSW at the network layer.

**Tech Stack:** React 19 + TypeScript + Vite, recharts ^3.11.3, Vitest + @testing-library/react + MSW, jsdom.

**Spec:** `docs/superpowers/specs/2026-12-11-dashboard-page-kpi-tiles-stage-funnel-an-design.md`

## Global Constraints

- **Do not modify any product code.** Everything under `frontend/src/{pages,components,types,test,__tests__}` and `frontend/package.json` / `package-lock.json` is complete and green. If a check in this plan fails, that is a finding to report, not a licence to rewrite.
- Frontend only: no backend files, no router changes, **no `react-router-dom`** dependency (spec D2).
- Install only with the project's own commands: `cd frontend && npm ci` (the lockfile is complete, recharts included). Never delete or hand-edit `package-lock.json` or `node_modules`; if any command dirties a tracked file, `git checkout -- <file>` before the final commit.
- Exact copy strings (already implemented — never change): `Loading…`, `Failed to load dashboard metrics.`, `No stage data.`, `No jobs.`; tile labels `Open jobs` / `Active candidates` / `Interviews this week` / `Offer acceptance rate`; acceptance rendered as `NN%` or `—`.
- Conventions per `AGENTS.md`: PascalCase component files; named exports for components, `export default` for the page; imports React → third-party → local; all API calls to `/api/*`; no `any`.
- Baseline verified in this sandbox on 2026-12-11 (Node 22.24, npm 10.9.9): **43/43 tests pass**, `npm run lint` exit 0, `npx tsc --noEmit` exit 0, backend `pytest` 22 passed. There is no CI config in the repo.

## Review Focus

Input classes the spec implies; every one is already pinned by an existing test (verification only — no new tests):

1. **Empty query params** — unset filters must not send `job_id=`/`from=`/`to=` empty values. → `DashboardPage.test.tsx` "refetches when a filter changes and omits empty params".
2. **`offer_acceptance_rate: null`** — tile shows `—`, not `NaN%`. → "empty state shows zeros and placeholders".
3. **Rapid filter changes (race)** — a slow earlier response must not overwrite a newer one. → "guards against stale responses".
4. **Zero/empty API payload** — zeros, `—` and the `No stage data.` / `No jobs.` placeholders appear with no error text. → "empty state shows zeros and placeholders".
5. **Network failure vs HTTP 500** — both reach the same error state with no unhandled rejection and no chart. → "shows error message on 500" and "shows error message on network failure".

---

### Task 1: Install locked dependencies

**Files:**
- None modified (verification only).

**Interfaces:**
- Consumes: `frontend/package.json` + `frontend/package-lock.json` (both committed, lockfile contains the `recharts` tree).
- Produces: a working `frontend/node_modules/` for Tasks 2–3.

- [ ] **Step 1: Run the locked install**

Run: `cd frontend && npm ci`
Expected: completes without error; `node_modules/` populated. (No `--include=dev` flag is needed — `NODE_ENV` is not `production` in a normal shell.)

- [ ] **Step 2: Confirm no tracked files changed**

Run: `git status --porcelain`
Expected: empty output (`node_modules/` is gitignored). If `package-lock.json` appears, run `git checkout -- frontend/package-lock.json` and stop — that means the lockfile is out of sync and must be reported, not fixed by hand.

### Task 2: Run the verification gate

**Files:**
- None modified.

**Interfaces:**
- Consumes: `frontend/node_modules/` from Task 1.
- Produces: evidence the branch is green (record outputs in the PR description).

- [ ] **Step 1: Frontend tests**

Run: `cd frontend && npm test`
Expected: `Test Files 4 passed`, `Tests 43 passed`. Benign noise you may see and must ignore: recharts' jsdom `width(0)/height(0)` warning and Node's `EnvHttpProxyAgent is experimental` warning.

- [ ] **Step 2: Frontend lint**

Run: `cd frontend && npm run lint`
Expected: exit 0, no errors.

- [ ] **Step 3: Frontend typecheck**

Run: `cd frontend && npx tsc --noEmit`
Expected: exit 0, no output.

- [ ] **Step 4: Dashboard test files specifically (optional but cheap)**

Run: `cd frontend && npm test src/__tests__/DashboardPage.test.tsx src/__tests__/DashboardComponents.test.tsx`
Expected: 15 passed (7 + 8).

- [ ] **Step 5: Confirm the tree is still clean**

Run: `git status --porcelain`
Expected: empty output.

### Task 3: Commit the spec and plan

**Files:**
- Create: `docs/superpowers/specs/2026-12-11-dashboard-page-kpi-tiles-stage-funnel-an-design.md`
- Create: `docs/superpowers/plans/2026-12-11-dashboard-page-kpi-tiles-stage-funnel-an-plan.md`

**Interfaces:**
- Consumes: Tasks 1–2 passing.
- Produces: the committed docs for the PR.

- [ ] **Step 1: Commit only the spec and plan**

```bash
git add docs/superpowers/specs/2026-12-11-dashboard-page-kpi-tiles-stage-funnel-an-design.md \
        docs/superpowers/plans/2026-12-11-dashboard-page-kpi-tiles-stage-funnel-an-plan.md
git commit -m "docs: spec and implementation plan for #115 Dashboard page — KPI tiles, stage funnel and filters"
```

- [ ] **Step 2: Confirm a clean tree**

Run: `git status --porcelain`
Expected: empty output.

- [ ] **Step 3: PR prep (informational — the orchestrating step opens the PR, not this plan)**

PR title must start with `#115:` and the body must say `Closes #115` (ticket DoD). The PR cannot **merge** until blockers #114 (`GET /metrics/overview`) and #47 (React Router + `/dashboard` route) merge to `main` first. After #47 merges, register `<Route path="/dashboard" element={<DashboardPage />} />` in #47's router — do **not** add routing or `react-router-dom` in this PR.

---

## Handover

**Approach:** Issue #115 is already fully implemented on this branch: a frontend-only `/dashboard` page (`DashboardPage` fetch state machine over the assumed `GET /api/metrics/overview` contract from #114, auto-refetch on filter change with a stale-response guard), four small components, metrics types, a jsdom `ResizeObserver` stub, and 15 MSW tests — all committed, with the lockfile synced (`npm ci` works). The remaining work is verification only: `npm ci`, then `npm test` (43/43), `npm run lint` (clean) and `npx tsc --noEmit` (clean), then commit the spec and plan. No rewrites, no backend, no React Router. If any check fails, report it rather than redesigning.

**Key files:**
- `frontend/src/pages/DashboardPage.tsx`, `frontend/src/components/{KpiTile,StageFunnel,JobsTable,MetricsFilters}.tsx`, `frontend/src/types/metrics.ts`, `frontend/src/test/setup.ts` — read-only, complete.
- `frontend/src/__tests__/DashboardPage.test.tsx`, `frontend/src/__tests__/DashboardComponents.test.tsx` — read-only, complete (15 tests).
- `frontend/package.json` / `frontend/package-lock.json` — read-only; `recharts ^3.11.3` declared and locked.
- Spec: `docs/superpowers/specs/2026-12-11-dashboard-page-kpi-tiles-stage-funnel-an-design.md`.

**Commands:**
- Install: `cd frontend && npm ci` (locked install; no `--include=dev` needed in a normal shell).
- Test: `cd frontend && npm test` — expected 43 passing. Single files: `cd frontend && npm test src/__tests__/DashboardPage.test.tsx` (7) / `src/__tests__/DashboardComponents.test.tsx` (8).
- Lint: `cd frontend && npm run lint` — expected clean.
- Typecheck: `cd frontend && npx tsc --noEmit` — expected exit 0.

**Baseline test failures:** none. Frontend 43/43 pass, lint and tsc clean, backend `pytest` 22 passed — all verified 2026-12-11 in this sandbox after `npm ci`. The earlier runs' reported defects (uncommitted `ResizeObserver` stub, ambiguous `getByText('Senior Engineer')`, missing lockfile recharts tree, 28 `React.act is not a function` failures) do **not** reproduce on the current branch head.

**Conventions:** PascalCase component files; named exports for components, `export default` for the page; imports React → third-party → local; inline styles only; all fetches to `/api/*` (Vite proxies and strips `/api`); snake_case JSON fields; no `any`; MSW `setupServer`/`resetHandlers` network-layer mocking; role/label-scoped queries (`getByLabelText`, `getByRole`) — never bare `getByText` on strings appearing in both a `<select>` option and a table row; Conventional Commits; never hand-edit or delete the lockfile.

**Risks / tricky spots:**
- **Merge order:** blockers #114 and #47 must merge to `main` before this PR can merge. The PR may be opened (`#115: …`, `Closes #115`) but stays unmerged until then.
- **#114 contract drift:** when #114 merges, confirm field names, `offer_acceptance_rate` 0–1 vs percent, and stage ordering against `frontend/src/types/metrics.ts`; fix in one small follow-up if different.
- **#47 router:** route registration and any "Dashboard" nav link happen in #47 (`AppLayout.tsx`, `react-router-dom` v6); `DashboardPage` uses no router APIs, so it drops in unchanged.
- **Benign console noise:** recharts' `width(0)/height(0)` jsdom warning and Node's `EnvHttpProxyAgent` experimental warning are cosmetic; tests assert via `role="img" aria-label="Stage funnel"`, never SVG internals — keep it that way.
- **Sandbox pip:** backend deps need a venv (`python -m venv /workspace/.venv`) or `--break-system-packages` (PEP 668 externally-managed); irrelevant to this frontend-only ticket.

**Out of scope:** the metrics backend endpoint (#114); React Router / `AppLayout` / navbar / route registration (#47); epic #64 siblings (upcoming-interviews list, exports); debounced or Apply-button filters; URL query-string sync; pagination; styling beyond inline styles; the cosmetic recharts jsdom warning.