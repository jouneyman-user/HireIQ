# GET /resumes/ optional limit Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an optional `limit` query parameter (1–100, invalid → 422) to `GET /resumes/` that returns only the newest N resumes.

**Architecture:** Single change to the existing FastAPI router `list_resumes`: a typed `Query` parameter with `ge=1, le=100` and a conditional SQLAlchemy `.limit()`. FastAPI natively returns 422 for out-of-range/non-integer values.

**Tech Stack:** FastAPI, SQLAlchemy, pytest, FastAPI TestClient

**Spec:** `docs/superpowers/specs/2026-12-14-resumes-list-limit-design.md`

## Global Constraints

- `limit` bounds are exactly 1 and 100 inclusive (spec, "Expected").
- Order stays `Resume.uploaded_at.desc()` (newest first), unchanged.
- Response shape unchanged: JSON list of resume dicts from `_to_dict()`.
- No new dependencies; backend only (`backend/` module boundary).
- Verification: `cd backend && pytest` (backend) and `make lint` (ruff + frontend).

## Review Focus

- `limit=100` (upper boundary) must succeed, not 422 — pinned by Task 1's boundary test.
- `limit` larger than the number of rows must return all rows — pinned by Task 1.
- Omitting `limit` must not change today's response — pinned by Task 1 (and the existing suite).
- Non-integer `limit` (`abc`) must 422 — pinned by Task 1.

---

### Task 1: Optional `limit` on `GET /resumes/`

**Files:**
- Modify: `backend/app/routers/resumes.py`
- Test: `backend/tests/test_resumes.py`

**Interfaces:**
- Consumes: existing `_to_dict(resume: Resume) -> dict`, `Resume` model with `uploaded_at`, existing `client = TestClient(app)` and `reset_db` fixture in the test file.
- Produces: `list_resumes(limit: int | None, db: Session)` — query parameter `limit`, optional, 1–100, else 422.

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_resumes.py` (follow the existing helper style;
upload `_txt_file()` resumes to create rows; make `uploaded_at` deterministic
if needed — rows are created in order, so the last upload is newest):

```python
def test_list_without_limit_returns_all():
    # 3 uploads, GET /resumes/ → 3 results (existing suite may already cover;
    # keep this one explicit for the ticket's "no limit" case).

def test_list_with_valid_limit_returns_newest_first():
    # 3 uploads, GET /resumes/?limit=2 → 2 results, newest first.

def test_list_limit_larger_than_count_returns_all():
    # 2 uploads, GET /resumes/?limit=10 → 2 results.

@pytest.mark.parametrize("bad_limit", ["0", "-1", "101", "abc"])
def test_list_invalid_limit_returns_422(bad_limit):
    # GET /resumes/?limit=<bad_limit> → 422.
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && pytest tests/test_resumes.py -k limit -v`
Expected: the 422/limit-behaviour tests FAIL (parameter currently ignored or
unvalidated — FastAPI ignores unknown query params today, so limit tests fail
on wrong counts / 200 instead of 422).

- [ ] **Step 3: Implement in `backend/app/routers/resumes.py`**

Change the `list_resumes` signature to accept
`limit: int | None = Query(None, ge=1, le=100)` (import `Query` from fastapi),
build the ordered query, apply `.limit(limit)` only when `limit is not None`,
and return the same list comprehension as today.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && pytest -v`
Expected: all tests PASS (58 baseline + new tests).

- [ ] **Step 5: Lint**

Run: `make lint`
Expected: ruff and frontend checks pass.

- [ ] **Step 6: Commit**

```bash
git add backend/app/routers/resumes.py backend/tests/test_resumes.py
git commit -m "feat: add optional limit query param to GET /resumes/ (#145)"
```

---

## Handover

- **Approach:** typed FastAPI `Query` param (`ge=1, le=100`) + SQLAlchemy `.limit()`; native 422 for invalid values. Rejected: manual string parsing (duplicates framework behaviour).
- **Key files:** `backend/app/routers/resumes.py` (`list_resumes`), `backend/tests/test_resumes.py`.
- **Commands:** `cd backend && pytest` (tests), `make lint` (ruff + eslint + tsc). Backend-only change; frontend tests unaffected but `make lint` covers the repo.
- **Baseline failures:** none — 58 passed before the change.
- **Conventions:** Conventional Commits; snake_case; type annotations required; tests via TestClient with `reset_db` fixture.
- **Risks:** essentially none — behaviour when `limit` omitted is byte-identical; `.limit()` is additive.
- **Out of scope:** pagination/offset, sorting params, frontend consumption.