# Spec — #140: Metrics overview silently returns nothing when "from" is after "to"

## Goal

`GET /metrics/overview` must reject a reversed date range: when the `from`
query param is a later date than `to`, the endpoint must respond **422** with
the message **"from must be on or before to"** instead of returning 200 with an
empty `avg_days_per_stage` list.

## Context

- Ticket: https://github.com/jouneyman-user/HireIQ/issues/140 (`type: bug`,
  `backend`, `priority: P2`, `points: 1`, `status: ready-for-agent`).
  Reporter: regojoyson.
- Triage comment: fix is "return 422 with 'from must be on or before to' when
  `from` > `to`, plus a route test for the error case". It also notes one
  optional detail: "whether `from == to` and missing `from`/`to` params should
  behave the same way."
- Bug-repro comment confirms the repro and ships the exact failing test file:
  `backend/tests/test_issue_140_reversed_date_range.py`
  (`test_issue_140_from_after_to_returns_422` asserting `status_code == 422`
  and `"from must be on or before to" in response.text`).
- Relevant code:
  - `backend/app/routers/metrics.py` — `get_metrics_overview()` (line ~224):
    `date_from` / `date_to` are parsed by FastAPI as `date | None` with aliases
    `from` / `to`, then passed straight through. There is no cross-check.
  - `_avg_days_per_stage()` (lines ~97–135): the window is
    `changed_at >= lower AND changed_at < upper`; when `lower > upper` the
    condition is inherently empty, so the endpoint returns 200 with an empty
    `avg_days_per_stage` and no other visible effect.
  - Existing 422 pattern for business-rule violations in this repo:
    `raise HTTPException(status_code=422, detail="...")` — see
    `backend/app/routers/generate.py` (lines 54–62) and
    `backend/app/routers/resumes.py` (line 68). `metrics.py` already uses the
    same pattern for the 404 in `_resolve_job` (line 60).
- Related context: #114 built the endpoint (spec:
  `docs/superpowers/specs/2026-12-11-metrics-overview-endpoint-design.md`) and
  never specified range validation; the frontend date filter
  (`frontend/src/components/MetricsFilters.tsx`) lets users pick the two dates
  independently, so a reversed range is reachable from the dashboard UI.
- Baseline (verified before this spec was written, on branch
  `feat/140-metrics-overview-silently-returns-nothin`): `python -m pytest -q`
  from `backend/` → **58 passed, 0 failures** (1 pre-existing SQLAlchemy
  `MovedIn20Warning`). `ruff check .` from `backend/` → **10 pre-existing
  findings** (I001 ×4, UP017, B008 ×4, ASYNC230, DTZ003) — none in the code
  this fix touches. Do not fix them; do not add new ones.

## Decisions

1. **Where to put the check — route or `_avg_days_per_stage`?**
   Decision: in the route, `get_metrics_overview()` in
   `backend/app/routers/metrics.py`, immediately at the top of the function
   body (before `_resolve_job`).
   Reason: the validation is about the request's query params, not about the
   aggregation; it must fire regardless of which metric fields would be
   affected, and the route is where the ticket and triage put it. Putting it
   in `_avg_days_per_stage` would also delay the 422 behind a 404 check.

2. **Comparison: `from > to` rejects; `from == to` is valid.**
   Decision: reject only when `date_from > date_to` (strict). `from == to`
   (single-day range) is accepted.
   Reason: the ticket says the expected error is for `from` "later than" `to`,
   and the triage's own error wording is "from must be **on or before** to" —
   which explicitly permits equality. A single-day range is meaningful for
   this endpoint (`to` is already inclusive of its day), so rejecting it would
   be an unrequested behaviour change.

3. **Missing `from` or missing `to` stays valid (half-open windows unchanged).**
   Decision: the check only runs when both `date_from` and `date_to` are not
   `None`. Any combination where one side is missing keeps the current 200
   behaviour.
   Reason: triage flagged the missing-param case as optional; the existing
   tests (`test_from_only_filter`, and the no-filter default) pin half-open
   and unbounded windows as valid behaviour. Changing them would break the
   endpoint's contract and tests for no ticket benefit (YAGNI).

4. **Mechanism: `HTTPException(422, detail=...)`, not a Pydantic model validator.**
   Decision: raise
   `HTTPException(status_code=422, detail="from must be on or before to")`.
   Reason: the repo already validates request data this way for business rules
   (`generate.py`, `resumes.py`); a Pydantic `model_validator` on a request
   schema would be a new pattern in this codebase and more code for one check.
   The exact string is pinned by the ticket's repro test, which asserts the
   message appears in the response body; FastAPI renders `detail` inside
   `{"detail": ...}`, so a plain substring assertion passes.

5. **Scope: backend only; no frontend change.**
   Decision: the frontend date pickers and error display are untouched.
   Reason: the ticket is labelled `backend`, triage estimated 1 point for
   "a small query-param validation plus a route test". The dashboard already
   surfaces API errors generically; adding a dedicated reversed-range message
   in the UI is a separate UX concern.

6. **Check runs before job resolution (422 wins over 404).**
   Decision: validate the range as the very first statement in the route, so
   a reversed range with an unknown `job_id` returns 422, not 404.
   Reason: cheap input validation belongs ahead of database work; also keeps
   the repro test's request (no `job_id`) on the simplest path. No existing
   test pins the reverse ordering.

## Approaches considered

1. **Route-level guard with `HTTPException` (chosen).** 2 lines in
   `get_metrics_overview()` plus a test file. Matches the repo's existing
   422-for-business-rule pattern exactly; smallest and easiest to reverse.
2. **Pydantic request schema with a cross-field validator.** More "frameworky",
   but introduces a request-model pattern this endpoint (and repo) doesn't
   use, more code than the bug warrants, and changes how the OpenAPI schema
   documents the params. Rejected: more machinery for one comparison.
3. **Silently swap `from`/`to` when reversed.** Would keep 200s coming, but
   hides the user's mistake — the opposite of the ticket's "clear message"
   expectation. Rejected: contradicts the requirement.

## Design

In `backend/app/routers/metrics.py`, `get_metrics_overview()` gains this as
its first statements:

```python
if date_from is not None and date_to is not None and date_from > date_to:
    raise HTTPException(
        status_code=422, detail="from must be on or before to"
    )
```

No other function changes. `_avg_days_per_stage` keeps its current semantics;
with the guard in place the empty-window case becomes unreachable via the API.

Response contract after the change:

| Request | Before | After |
|---|---|---|
| `from=2026-12-10&to=2026-12-01` | 200, empty `avg_days_per_stage` | **422**, `{"detail": "from must be on or before to"}` |
| `from=2026-12-08&to=2026-12-08` | 200 | 200 (unchanged) |
| `from=2026-12-07` (no `to`) | 200 | 200 (unchanged) |
| `to=2026-12-07` (no `from`) | 200 | 200 (unchanged) |
| neither | 200 | 200 (unchanged) |
| `from=not-a-date` | 422 (FastAPI parse error) | 422 (unchanged) |

## Testing

- New test file `backend/tests/test_issue_140_reversed_date_range.py` with
  the content from the ticket's bug-repro comment (test
  `test_issue_140_from_after_to_returns_422`: 422 + message substring),
  written first and observed failing, per TDD.
- Existing suite must stay green: `backend/tests/test_metrics.py`
  (`test_from_to_filter_bounds_avg_days`, `test_from_only_filter`,
  `test_invalid_date_returns_422`) covers the unchanged valid-range and
  parse-error behaviour; the full baseline is 58 passed.
- Verification commands (run from `backend/`):
  - `python -m pytest tests/test_issue_140_reversed_date_range.py -q`
  - `python -m pytest -q` (expect 59 passed after the new test)
  - `ruff check .` (expect only the 10 pre-existing findings)

## Out of scope

- Any frontend change (date-picker constraints, inline error rendering).
- Rejecting or altering missing-`from`/missing-`to` behaviour.
- Swapping/auto-correcting reversed ranges instead of rejecting them.
- Fixing the 10 pre-existing `ruff` findings or the SQLAlchemy 2.0 deprecation
  warning.
- Rate limiting / auth / anything else on this endpoint.

## Open questions (for the human reviewer — none block implementation)

1. The 422 detail is the exact string "from must be on or before to" with no
   trailing period, while other 422 details in this repo end with a period
   ("The file is empty."). The repro test pins the no-period string; keep it
   verbatim unless the maintainer prefers punctuation consistency.
2. Whether a reversed range combined with an unknown `job_id` should prefer
   422 (chosen here — validation first) over 404; no ticket guidance.