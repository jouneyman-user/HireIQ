# Blank key_skills Rejection (Issue #135) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `POST /generate/` return 422 (before any AI call) when `key_skills` contains only blank/whitespace-only entries, and pass trimmed skills to the AI call otherwise.

**Architecture:** Validate and clean `key_skills` in the `GenerateRequest` Pydantic model with a `@field_validator` — strip each entry, drop empties, raise `ValueError` (FastAPI → 422) when nothing remains. The route body stays as-is (its existing `key_skills` emptiness check becomes harmless defensive code).

**Tech Stack:** FastAPI + Pydantic v2, pytest, ruff (Python backend in `backend/`).

**Spec:** `docs/superpowers/specs/2026-12-14-blank-key-skills-generate-design.md`

## Global Constraints

- Backend Python code only; run all commands from `backend/`.
- Dependencies: `pip install -r requirements.txt`. In this workspace a venv
  already exists at `/workspace/.venv` (use `/workspace/.venv/bin/pytest` and
  `/workspace/.venv/bin/ruff`), or create one and install `backend/requirements.txt`.
- Error message text must stay exactly: `key_skills must contain at least one entry.`
- Baseline (re-verified 2026-12-14 on `main` @ 304793a): **all 58 backend
  tests pass** — the original 55 plus 3 tests for this very issue that were
  already merged (`b217234`, `b8cea9e`). Pre-existing `ruff check .` errors
  (10) live in other files — do not fix them.
- Follow TDD: failing test first, then implementation.

## Current state — read before starting

**The fix for #135 is ALREADY IMPLEMENTED AND MERGED on `main`.**
`backend/app/routers/generate.py` already contains the
`validate_key_skills` field validator, and
`backend/tests/test_issue_135_blank_key_skills.py` already exists with 3
passing tests. If you are working from a branch cut from current `main`,
**do not re-implement**: go straight to Task 1 (verify-only) and stop. Only
execute Tasks 2–3 if you find the fix is absent from your checkout (e.g. you
are on an older branch that predates commit `b217234`).

## Review Focus

- `key_skills: ["", "   "]` → must be 422 and the Claude call must NOT be invoked (Task 1 test 1).
- `key_skills: ["  "]` (single blank entry) → must be 422 (Task 1 test 2).
- `key_skills: [" Python ", "   ", "FastAPI"]` → must be 200 and the service must receive `key_skills=["Python", "FastAPI"]` (trimmed, blanks dropped) (Task 1 test 3).
- Existing 422 cases (empty list, blank resume_text/job_title/seniority_level) must keep passing (Task 1 full-suite run).
- The 422 body for this failure is Pydantic's `{"detail": [...]}` envelope, not a plain string — confirm no consumer parses `detail` as a string (spec Open questions).

---

### Task 1: Verify the fix on the current branch (no-op if already merged)

**Files:**
- Check: `backend/app/routers/generate.py`
- Check: `backend/tests/test_issue_135_blank_key_skills.py`

**Interfaces:**
- Consumes: existing `GenerateRequest` model with `validate_key_skills` validator in `backend/app/routers/generate.py`.
- Produces: confirmation that the whole backend suite passes and the touched files lint clean.

- [ ] **Step 1: Check whether the fix is present**

Run (from `backend/`): `grep -n "validate_key_skills" app/routers/generate.py && ls tests/test_issue_135_blank_key_skills.py`
Expected on current `main`: both present (validator defined at ~line 22, test file exists).
- If **present** → run Steps 3–5, then STOP; the ticket needs no code changes.
- If **absent** → continue to Task 2.

- [ ] **Step 2: (only if absent) skip to Task 2**

- [ ] **Step 3: Run the focused tests**

Run: `pytest tests/test_issue_135_blank_key_skills.py -q`
Expected: `3 passed`.

- [ ] **Step 4: Run the full backend suite**

Run: `pytest -q`
Expected: `58 passed` (current `main` baseline; an older checkout without the fix's tests would show 55 baseline + 3 new after Tasks 2–3).

- [ ] **Step 5: Lint the touched files**

Run: `ruff check app/routers/generate.py tests/test_issue_135_blank_key_skills.py`
Expected: `All checks passed!` (repo-wide `ruff check .` still reports the 10 pre-existing errors in other files — leave them alone.)

No commit: this task changes nothing.

### Task 2: (only if the fix is absent) Failing reproduction test + trim/validate in the request schema

**Files:**
- Create: `backend/tests/test_issue_135_blank_key_skills.py`
- Modify: `backend/app/routers/generate.py`

**Interfaces:**
- Consumes: existing `GenerateRequest` model and `generate_questions` endpoint in `backend/app/routers/generate.py`; mocked service `app.routers.generate.generate_interview_questions` in tests.
- Produces: `GenerateRequest.key_skills` is always a non-empty list of trimmed strings after model validation (invariant the route and service rely on).

- [ ] **Step 1: Write the failing test**

Create `backend/tests/test_issue_135_blank_key_skills.py` with exactly this content (from the bug-repro comment on #135):

```python
"""Reproduction for issue #135: POST /generate accepts key_skills that are
only blank strings.

A payload with `key_skills: ["", "   "]` is accepted and the request goes
on to the AI call, as if skills had been given. Expected: 422 with a clear
message, the same as when `key_skills` is an empty list — blank or
whitespace-only entries should not count as skills.
"""
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

_SAMPLE_QUESTIONS = {
    "technical": [
        {"text": "Q-T1", "follow_up": "FU-T1", "what_to_listen_for": "W-T1"},
    ],
    "behavioural": [
        {"text": "Q-B1", "follow_up": "FU-B1", "what_to_listen_for": "W-B1"},
    ],
    "culture_fit": [
        {"text": "Q-C1", "follow_up": "FU-C1", "what_to_listen_for": "W-C1"},
    ],
}


def _valid_payload() -> dict:
    return {
        "resume_text": "Alice has 5 years of Python backend experience building REST APIs.",
        "job_title": "Backend Engineer",
        "seniority_level": "Senior",
        "key_skills": ["Python", "FastAPI", "PostgreSQL"],
    }


@patch("app.routers.generate.generate_interview_questions", return_value=_SAMPLE_QUESTIONS)
def test_issue_135_blank_only_key_skills_returns_422(mock_gen):
    """key_skills with only blank/whitespace entries must return 422, not go to the AI call."""
    payload = _valid_payload()
    payload["key_skills"] = ["", "   "]
    response = client.post("/generate/", json=payload)
    mock_gen.assert_not_called()
    assert response.status_code == 422, (
        f"Expected 422 for blank-only key_skills, got {response.status_code}"
    )
```

- [ ] **Step 2: Run test to verify it fails**

Run (from `backend/`): `pytest tests/test_issue_135_blank_key_skills.py -q`
Expected: FAIL — `AssertionError: Expected 'generate_interview_questions' to not have been called. Called 1 times.` and status 200 instead of 422.

- [ ] **Step 3: Implement the model validator**

In `backend/app/routers/generate.py`: add `field_validator` to the pydantic import (`from pydantic import BaseModel, field_validator`) and add a validator to `GenerateRequest` that trims entries, drops empty ones, and raises `ValueError` when nothing remains:

```python
@field_validator("key_skills")
@classmethod
def validate_key_skills(cls, v: list[str]) -> list[str]:
    cleaned = [s.strip() for s in v if s.strip()]
    if not cleaned:
        raise ValueError("key_skills must contain at least one entry.")
    return cleaned
```

Change nothing else — the route body's existing checks stay (the `key_skills` emptiness check is now belt-and-braces but harmless).

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_issue_135_blank_key_skills.py -q`
Expected: PASS (1 passed).

- [ ] **Step 5: Commit**

```bash
git add backend/tests/test_issue_135_blank_key_skills.py backend/app/routers/generate.py
git commit -m "fix: reject blank-only key_skills on POST /generate #135"
```

### Task 3: (only if the fix is absent) Lock in trim/keep behaviour and full-suite regression

**Files:**
- Modify: `backend/tests/test_issue_135_blank_key_skills.py` (append tests)

**Interfaces:**
- Consumes: `GenerateRequest.validate_key_skills` from Task 2 (trimmed, non-empty `key_skills` reaches `generate_interview_questions`).
- Produces: regression coverage proving valid mixed/padded skills still succeed and arrive trimmed; the whole backend suite passes.

- [ ] **Step 1: Write the extra tests**

Append to `backend/tests/test_issue_135_blank_key_skills.py`:

```python
@patch("app.routers.generate.generate_interview_questions", return_value=_SAMPLE_QUESTIONS)
def test_issue_135_single_blank_key_skill_returns_422(mock_gen):
    """A single whitespace-only entry must also be rejected."""
    payload = _valid_payload()
    payload["key_skills"] = ["  "]
    response = client.post("/generate/", json=payload)
    mock_gen.assert_not_called()
    assert response.status_code == 422


@patch("app.routers.generate.generate_interview_questions", return_value=_SAMPLE_QUESTIONS)
def test_issue_135_mixed_blank_and_valid_skills_passes_trimmed(mock_gen):
    """Blank entries are dropped; remaining skills are trimmed before the AI call."""
    payload = _valid_payload()
    payload["key_skills"] = [" Python ", "   ", "FastAPI"]
    response = client.post("/generate/", json=payload)
    assert response.status_code == 200
    mock_gen.assert_called_once()
    assert mock_gen.call_args.kwargs["key_skills"] == ["Python", "FastAPI"]
```

- [ ] **Step 2: Run the new tests**

Run: `pytest tests/test_issue_135_blank_key_skills.py -q`
Expected: PASS (3 passed) — these should pass immediately since Task 2 implemented the behaviour; if any fail, the validator is wrong, fix it before continuing.

- [ ] **Step 3: Run the full backend suite**

Run: `pytest -q`
Expected: all tests pass — 58 passed (55 baseline + 3 new).

- [ ] **Step 4: Lint the touched file**

Run: `ruff check app/routers/generate.py tests/test_issue_135_blank_key_skills.py`
Expected: no errors. (Repo-wide `ruff check .` still reports the 10 pre-existing errors in other files — leave them alone.)

- [ ] **Step 5: Commit**

```bash
git add backend/tests/test_issue_135_blank_key_skills.py
git commit -m "test: cover trim-and-reject key_skills behaviour #135"
```

## Handover

- **Approach:** Add a Pydantic `@field_validator("key_skills")` on `GenerateRequest` that strips each entry, drops blank ones, and raises `ValueError("key_skills must contain at least one entry.")` when the cleaned list is empty — FastAPI turns that into a 422 before the Claude call. Trimmed skills flow to `generate_interview_questions`. The route body is untouched. **Note: this is already implemented and merged on `main` (`b217234`, `b8cea9e`); on a current-main checkout the plan reduces to the verify-only Task 1, and no code changes are expected.**
- **Key files:** `backend/app/routers/generate.py` (model + validator), `backend/tests/test_issue_135_blank_key_skills.py` (repro + regression tests), `docs/superpowers/specs/2026-12-14-blank-key-skills-generate-design.md` (spec), this plan.
- **Test command:** `cd backend && pytest -q` (full suite; expect 58 passed on current `main`). Focused: `pytest tests/test_issue_135_blank_key_skills.py -q`.
- **Lint command:** `cd backend && ruff check app/routers/generate.py tests/test_issue_135_blank_key_skills.py` (expect clean).
- **Typecheck command:** none configured for the backend (no mypy/pyright in requirements.txt or Makefile).
- **Baseline failures:** none — 58/58 backend tests passed at baseline (re-verified 2026-12-14, `main` @ 304793a). `ruff check .` repo-wide has 10 pre-existing errors in `app/database.py`, `app/routers/health.py`, `app/routers/resumes.py`, `migrations/init_db.py` — pre-existing, out of scope.
- **Conventions:** one `test_issue_<N>_<slug>.py` per bug (see `test_issue_119_empty_resume.py`, `test_issue_133_whitespace_only_txt.py`); mock the Claude call with `@patch("app.routers.generate.generate_interview_questions", ...)`; run commands from `backend/`; commit message style `fix: <what> #<issue>`.
- **Risks:** the 422 body shape for model-validator errors is Pydantic's `{"detail": [...]}` envelope rather than the plain-string `{"detail": "..."}` the route's `HTTPException`s return — tests only assert the status code, so this is accepted, but a reviewer should confirm API consumers don't parse `detail` as a string. If a duplicate re-implementation is attempted from an older branch, it would collide with the merged fix — check `git log -- backend/app/routers/generate.py` first.
- **Out of scope:** removing the now-redundant `if not payload.key_skills:` route check; fixing pre-existing ruff errors; stricter key_skills rules (max count, length, dedup); moving other field validation into the schema; frontend changes.
