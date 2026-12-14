# Reversed Date-Range Rejection on /metrics/overview (#140) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `GET /metrics/overview` return 422 with `"from must be on or before to"` when the `from` query param is later than `to`, instead of 200 with an empty `avg_days_per_stage`.

**Architecture:** A two-line guard at the top of the `get_metrics_overview()` route in `backend/app/routers/metrics.py`, raising `HTTPException(status_code=422, ...)` — the same pattern `generate.py` and `resumes.py` already use for business-rule validation. No other function changes; `_avg_days_per_stage` keeps its semantics.

**Tech Stack:** Python 3.10+ / FastAPI / SQLAlchemy / pytest / httpx (TestClient) / ruff.

**Spec:** `docs/superpowers/specs/2026-12-14-metrics-reversed-date-range-design.md`

## Global Constraints

- Python 3.10+; dependencies: `pip install -r backend/requirements.txt` from `backend/` (a venv already exists at `/workspace/.venv` — use `/workspace/.venv/bin/python -m pytest` and `/workspace/.venv/bin/ruff`).
- The error detail string is pinned verbatim: `from must be on or before to` (no trailing period) — the repro test asserts this substring in the response body.
- The check runs only when **both** `from` and `to` are present; missing-either half-open windows and the unbounded case keep their current 200 behaviour.
- `from == to` (single-day range) stays valid (200).
- Do not modify `_avg_days_per_stage` or any other existing function; do not touch the frontend.
- Do not fix any pre-existing `ruff` findings; `ruff check .` from `backend/` must not gain new errors.
- Baseline test suite (verified on this branch): **58 passed, 0 failed** (1 pre-existing `MovedIn20Warning`). After this plan: 59 passed.
- Follow the repo's test-file convention: docstring-first test modules under `backend/tests/` named `test_issue_<N>_*.py`, with the `reset_db` autouse fixture (copy the pattern from `backend/tests/test_issue_119_empty_resume.py` / the repro comment's test).
- Run all test commands from `backend/`.

## Review Focus

- Reversed range **with** an otherwise-valid request (no `job_id`) — must 422, not 200 — pinned by the repro test in Task 1.
- Reversed range **combined with an unknown `job_id`** — validation runs first, so 422 (not 404) — pinned by the extra test in Task 1.
- `from == to` (single-day range) — must stay 200, since the error message permits equality — pinned by the extra test in Task 1.
- `from` without `to`, and `to` without `from` — must stay 200 (half-open windows unchanged) — pinned by the extra test in Task 1 (existing `test_from_only_filter` in `test_metrics.py` pins `from`-only against seeded data; the extra test pins both param combos against an empty DB).
- Malformed dates (`from=not-a-date`) — must stay FastAPI's standard 422 parse error — pinned by existing `test_metrics.py::test_invalid_date_returns_422`, run in Task 2.
- Valid reversed-order check must not fire on the normal valid range `from <= to` — pinned by existing `test_metrics.py::test_from_to_filter_bounds_avg_days`, run in Task 2.

---

### Task 1: Failing test file + route guard

**Files:**
- Create: `backend/tests/test_issue_140_reversed_date_range.py`
- Modify: `backend/app/routers/metrics.py` (inside `get_metrics_overview()`, line ~224, as the first statements of the function body — before `resolved_job = _resolve_job(...)`)
- Test: `backend/tests/test_issue_140_reversed_date_range.py`

**Interfaces:**
- Consumes: nothing from earlier tasks.
- Produces: no new public functions. Behaviour produced: `GET /metrics/overview?from=<later>&to=<earlier>` returns 422 with body `{"detail": "from must be on or before to"}`; every other from/to combination keeps its current response.

- [ ] **Step 1: Write the failing test file**

Create `backend/tests/test_issue_140_reversed_date_range.py` with the exact content from the ticket's bug-repro comment, plus the extra tests from the Review Focus appended:

```python
"""Reproduction for issue #140: GET /metrics/overview silently returns
nothing when ``from`` is after ``to``.

A request with ``?from=2026-12-10&to=2026-12-01`` currently returns 200 with
an empty ``avg_days_per_stage`` list, with no hint that the dates are
backwards. Expected: 422 with a clear message ("from must be on or before
to") when ``from`` is later than ``to``.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import Base, engine
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_db():
    """Fresh DB schema per test (same pattern as test_metrics.py)."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def test_issue_140_from_after_to_returns_422():
    response = client.get("/metrics/overview", params={"from": "2026-12-10", "to": "2026-12-01"})

    assert response.status_code == 422, (
        f"expected 422 for a reversed date range, got {response.status_code} "
        f"with body {response.text}"
    )
    assert "from must be on or before to" in response.text


def test_issue_140_reversed_range_with_unknown_job_still_422():
    """Validation runs before job resolution: 422 wins over 404."""
    response = client.get(
        "/metrics/overview",
        params={"from": "2026-12-10", "to": "2026-12-01", "job_id": "No Such Job"},
    )
    assert response.status_code == 422
    assert "from must be on or before to" in response.text


def test_issue_140_equal_dates_are_valid():
    """``from == to`` is a valid single-day range (the message permits equality)."""
    response = client.get("/metrics/overview", params={"from": "2026-12-05", "to": "2026-12-05"})
    assert response.status_code == 200


def test_issue_140_half_open_windows_stay_valid():
    """Missing from or to keeps the current half-open behaviour (200)."""
    from_only = client.get("/metrics/overview", params={"from": "2026-12-07"})
    assert from_only.status_code == 200
    to_only = client.get("/metrics/overview", params={"to": "2026-12-07"})
    assert to_only.status_code == 200
```

(The unused `Session` import mirrors `test_metrics.py` style and is intentional — keep it as in the repro comment.)

- [ ] **Step 2: Run the tests to verify the repro test fails**

Run: `cd backend && /workspace/.venv/bin/python -m pytest tests/test_issue_140_reversed_date_range.py -q`
Expected: `test_issue_140_from_after_to_returns_422` and
`test_issue_140_reversed_range_with_unknown_job_still_422` FAIL (got 200 /
404, expected 422); the two edge-case tests PASS (they pin unchanged
behaviour). 2 failed, 2 passed.

- [ ] **Step 3: Add the guard in `get_metrics_overview()`**

In `backend/app/routers/metrics.py`, as the first statements of
`get_metrics_overview()`'s body (before the `resolved_job = _resolve_job(...)`
line), add exactly:

```python
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(
            status_code=422, detail="from must be on or before to"
        )
```

`HTTPException` is already imported in this module (used by `_resolve_job`).
Change nothing else in the file.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `cd backend && /workspace/.venv/bin/python -m pytest tests/test_issue_140_reversed_date_range.py -q`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add backend/tests/test_issue_140_reversed_date_range.py backend/app/routers/metrics.py
git commit -m "fix: reject reversed from/to date range on /metrics/overview #140"
```

### Task 2: Full regression + lint verification

**Files:**
- Modify: nothing (verification only)
- Test: `backend/tests/` (whole suite)

**Interfaces:**
- Consumes: Task 1's route behaviour.
- Produces: nothing; confirms no regressions.

- [ ] **Step 1: Run the whole backend suite**

Run: `cd backend && /workspace/.venv/bin/python -m pytest -q`
Expected: **62 passed** (58 baseline + 4 new), 0 failed, with the 1 pre-existing `MovedIn20Warning`. In particular `test_metrics.py::test_from_to_filter_bounds_avg_days`, `test_metrics.py::test_from_only_filter` and `test_metrics.py::test_invalid_date_returns_422` must still pass. If the count differs, investigate before committing anything further.

- [ ] **Step 2: Run ruff**

Run: `cd backend && /workspace/.venv/bin/ruff check .`
Expected: exit code 1 with exactly the **10 pre-existing findings** (I001 ×4, UP017, B008 ×4, ASYNC230, DTZ003) — none newly reported in `backend/tests/test_issue_140_reversed_date_range.py` or `backend/app/routers/metrics.py` beyond what already existed. Do NOT run `ruff --fix` and do NOT fix existing findings.

- [ ] **Step 3: Confirm the working tree is clean**

Run: `git status --porcelain`
Expected: empty output (pytest may create `backend/hireiq.db`, `.pytest_cache`, `.ruff_cache` — these are already gitignored; if `git status --porcelain` shows anything else, stop and investigate).

---

## Handover

- **Approach:** Add a two-line guard at the top of `get_metrics_overview()` in `backend/app/routers/metrics.py`: when both `date_from` and `date_to` are present and `date_from > date_to`, raise `HTTPException(status_code=422, detail="from must be on or before to")` — the repo's existing pattern for business-rule validation (`generate.py`, `resumes.py`). `from == to` and half-open windows stay valid; nothing else in the file changes.
- **Key files:**
  - `backend/app/routers/metrics.py` — the only production file to modify (guard as first statements of `get_metrics_overview()`, line ~232, before the `resolved_job` line).
  - `backend/tests/test_issue_140_reversed_date_range.py` — new test file (content given verbatim in Task 1).
  - `docs/superpowers/specs/2026-12-14-metrics-reversed-date-range-design.md` — the spec.
- **Test command:** `cd backend && /workspace/.venv/bin/python -m pytest -q` (expect **62 passed**). New-file check: `cd backend && /workspace/.venv/bin/python -m pytest tests/test_issue_140_reversed_date_range.py -q` (expect 4 passed).
- **Lint command:** `cd backend && /workspace/.venv/bin/ruff check .` — must still report only the 10 pre-existing findings; do not fix them, do not introduce new ones.
- **Typecheck command:** none — the backend is plain Python with no typechecker configured; `ruff check .` is the only static check.
- **Baseline failures:** none in pytest (58 passed, 1 pre-existing `MovedIn20Warning` from SQLAlchemy 2.0 — leave it). Pre-existing: `ruff check .` from `backend/` reports 10 findings (I001 ×4, UP017, B008 ×4, ASYNC230, DTZ003) — these exist on `main` and are out of scope. Dependencies were installed via `pip install -r backend/requirements.txt` into the venv at `/workspace/.venv`; call `/workspace/.venv/bin/python -m pytest` directly if the venv is not activated.
- **Conventions:** test modules are docstring-first, named `test_issue_<N>_*.py`, and use the `reset_db` autouse fixture that creates/drops the schema per test (see `backend/tests/test_metrics.py`). 422-for-business-rule responses use `HTTPException(status_code=422, detail="...")` with a plain lowercase sentence (see `backend/app/routers/generate.py`). Commit messages follow `fix: ... #<issue>` style (see `git log`). Run tests from `backend/`.
- **Risks / tricky spots:**
  - The error string is pinned byte-for-byte by the repro test: `from must be on or before to` — no trailing period, no capitalisation change; FastAPI wraps it as `{"detail": "..."}` and the test asserts a substring, so keep `detail` exactly that string.
  - The guard must run **before** `_resolve_job` so a reversed range with an unknown `job_id` returns 422, not 404 (pinned by an extra test).
  - Do not change the comparison to `>=` — `from == to` must stay 200 (the message wording "on or before" permits equality).
  - The repro test's unused `Session` import matches repo test style; ruff is not configured to flag it in existing tests — keep the file as given in Task 1 and don't "tidy" imports (ruff I001 findings elsewhere are pre-existing and must not grow).
- **Out of scope:** frontend changes (date-picker constraints, error display); rejecting/altering missing-`from`/`to` behaviour; auto-swapping reversed ranges; fixing pre-existing ruff findings or the SQLAlchemy deprecation warning.