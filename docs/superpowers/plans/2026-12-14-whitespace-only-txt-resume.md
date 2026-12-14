# Whitespace-Only TXT Resume (#133) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make a `text/plain` resume containing only whitespace upload with `text_length: 0` and an `extraction_warning`, matching the scanned-PDF behaviour.

**Architecture:** The fix lives entirely in the upload route: change the truthiness check on the extracted text from `if text:` to `if text.strip():`, and make the "no text" warning message content-type-aware (PDF keeps its existing message; anything else — i.e. TXT in practice — gets a new TXT message). The parser service is untouched.

**Tech Stack:** Python 3.10+ / FastAPI / SQLAlchemy / pytest / httpx (TestClient) / ruff.

**Spec:** `docs/superpowers/specs/2026-12-14-whitespace-only-txt-resume-design.md`

## Global Constraints

- Python 3.10+; install deps with `pip install -r backend/requirements.txt` (run from `backend/` via `make install` or the venv at `/workspace/.venv` if already created).
- Do not modify `backend/app/services/resume_parser.py` or its existing tests.
- Do not change the existing PDF warning string `"PDF contains no extractable text (is it a scan?)"`.
- Do not fix any pre-existing `ruff` findings; `ruff check .` from `backend/` must not gain new errors.
- Baseline test suite: 51 passed, 0 failed (run from `backend/`). After this plan: 53 passed.
- Follow the repo's test-file convention: docstring-first test modules under `backend/tests/` named `test_issue_<N>_*.py`, with the `reset_db` autouse fixture that monkeypatches `UPLOAD_DIR` and recreates/drops the schema (copy the pattern from `backend/tests/test_issue_119_empty_resume.py`).

## Review Focus

- A TXT file containing only tabs and `\r\n` line endings (not just spaces and `\n`) — must also count as no text. Pinned by the extra test in Task 1.
- A normal TXT upload must be unchanged (text stored, no warning) — pinned by existing `tests/test_resumes.py::test_upload_txt_stores_extracted_text`, run in Task 2.
- A scanned PDF must still get 201 + the original PDF warning wording — pinned by existing `tests/test_resumes.py::test_upload_scanned_pdf_returns_201_with_extraction_warning`, run in Task 2.
- A whitespace-only TXT upload must still return 201 and create the resume record (not a 4xx rejection like 0-byte files) — pinned by Task 1 tests asserting `status_code == 201`.
- The DB row for a whitespace-only upload must store `extracted_text=None` (not `""`), mirroring the scanned-PDF path — pinned by the extra DB assertion in Task 1.

---

### Task 1: Failing tests + route fix

**Files:**
- Create: `backend/tests/test_issue_133_whitespace_only_txt.py`
- Modify: `backend/app/routers/resumes.py` (inside `upload_resume()`, the `try` block around `extract_text`)
- Test: `backend/tests/test_issue_133_whitespace_only_txt.py`

**Interfaces:**
- Consumes: nothing from earlier tasks.
- Produces: no new public interfaces. Behaviour produced: `POST /resumes/` with a whitespace-only `text/plain` file returns 201 with `"text_length": 0`, `"extraction_warning": "TXT file contains no text (only whitespace?)"`, and a `Resume` row whose `extracted_text` is `None`.

- [ ] **Step 1: Write the failing test file**

Create `backend/tests/test_issue_133_whitespace_only_txt.py` with the exact content from the ticket's bug-repro comment, plus two additional tests from the Review Focus above. Copy this verbatim (imports and fixture included — it is the repro comment's test with additions appended):

```python
"""Reproduction for issue #133: a TXT resume with only blank lines is saved
as if it had text.

POST /resumes/ with a `text/plain` file containing only spaces and blank
lines should be treated as having no text: `text_length` should be 0 and the
response should carry an `extraction_warning`, like it does for a scanned
PDF. Instead, the API returns 201 with `text_length: 7` and no warning.
"""
import io

import pytest
from fastapi.testclient import TestClient

import app.routers.resumes as resumes_module
from app.database import Base, engine
from app.main import app

client = TestClient(app)

WHITESPACE_ONLY = b"   \n\n  "


@pytest.fixture(autouse=True)
def reset_db(tmp_path, monkeypatch):
    """Run against a fresh DB schema; redirect uploads to a temp directory."""
    monkeypatch.setattr(resumes_module, "UPLOAD_DIR", str(tmp_path))
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def _whitespace_txt_file():
    return ("file", ("blank.txt", io.BytesIO(WHITESPACE_ONLY), "text/plain"))


def test_issue_133_whitespace_only_txt_has_text_length_zero():
    """Whitespace-only text counts as no text: text_length should be 0."""
    response = client.post(
        "/resumes/",
        data={"candidate_name": "Alice", "candidate_email": "alice@test.com"},
        files=[_whitespace_txt_file()],
    )
    assert response.status_code == 201
    data = response.json()
    assert data["text_length"] == 0, (
        f"Expected text_length 0 for a whitespace-only TXT file, "
        f"got {data['text_length']}"
    )


def test_issue_133_whitespace_only_txt_carries_extraction_warning():
    """A whitespace-only TXT upload should carry an extraction_warning."""
    response = client.post(
        "/resumes/",
        data={"candidate_name": "Alice", "candidate_email": "alice@test.com"},
        files=[_whitespace_txt_file()],
    )
    assert response.status_code == 201
    data = response.json()
    assert "extraction_warning" in data, (
        "Expected an extraction_warning for a whitespace-only TXT file, "
        "but the response carries none"
    )


def test_issue_133_tabs_and_crlf_only_txt_has_text_length_zero():
    """Tabs and CRLF-only content also count as no text."""
    response = client.post(
        "/resumes/",
        data={"candidate_name": "Alice", "candidate_email": "alice@test.com"},
        files=[("file", ("blank.txt", io.BytesIO(b"\t\r\n \t\r\n"), "text/plain"))],
    )
    assert response.status_code == 201
    assert response.json()["text_length"] == 0


def test_issue_133_whitespace_only_txt_stores_none_extracted_text():
    """The stored row keeps extracted_text=None, like the scanned-PDF path."""
    response = client.post(
        "/resumes/",
        data={"candidate_name": "Alice", "candidate_email": "alice@test.com"},
        files=[_whitespace_txt_file()],
    )
    assert response.status_code == 201
    from app.database import SessionLocal
    from app.models.resume import Resume

    db = SessionLocal()
    try:
        resume = db.query(Resume).filter_by(candidate_email="alice@test.com").one()
        assert resume.extracted_text is None
    finally:
        db.close()
```

- [ ] **Step 2: Run the new tests to verify they fail**

Run: `cd backend && python -m pytest tests/test_issue_133_whitespace_only_txt.py -q`
Expected: **4 failed** — the two repro tests and the tabs/CRLF test fail with `text_length` 7 / missing warning, and `..._stores_none_extracted_text` fails because the row currently holds the 7-character string instead of `None`. If any test fails for an unrelated reason (import error, 500 status), the environment is wrong; stop and check that deps are installed.

- [ ] **Step 3: Implement the route fix**

In `backend/app/routers/resumes.py`, inside `upload_resume()`, replace:

```python
        text = extract_text(contents, file.content_type)
        if text:
            extracted_text = text
        else:
            extraction_warning = "PDF contains no extractable text (is it a scan?)"
```

with:

```python
        text = extract_text(contents, file.content_type)
        if text.strip():
            extracted_text = text
        else:
            if file.content_type == "application/pdf":
                extraction_warning = "PDF contains no extractable text (is it a scan?)"
            else:
                extraction_warning = "TXT file contains no text (only whitespace?)"
```

Nothing else in the route changes: `_to_dict()` already reports `text_length: 0` when `extracted_text` is `None`.

- [ ] **Step 4: Run the new tests to verify they pass**

Run: `cd backend && python -m pytest tests/test_issue_133_whitespace_only_txt.py -q`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add backend/tests/test_issue_133_whitespace_only_txt.py backend/app/routers/resumes.py
git commit -m "fix: treat whitespace-only TXT resumes as having no text #133"
```

### Task 2: Full regression + lint verification

**Files:**
- Modify: nothing (verification only)
- Test: `backend/tests/` (whole suite)

**Interfaces:**
- Consumes: Task 1's route behaviour.
- Produces: nothing; confirms no regressions.

- [ ] **Step 1: Run the whole backend suite**

Run: `cd backend && python -m pytest -q`
Expected: **55 passed** (51 baseline + 4 new), 0 failed. If the count differs, investigate before committing anything further.

- [ ] **Step 2: Run ruff**

Run: `cd backend && ruff check .`
Expected: exit code 1 with exactly the **10 pre-existing findings** (I001 ×4 in files not touched here, UP017, B008 ×4, ASYNC230, DTZ003 — none reported in `tests/test_issue_133_whitespace_only_txt.py`). Do NOT run `ruff --fix` and do NOT fix existing findings.

- [ ] **Step 3: Confirm the working tree is clean**

Run: `git status --porcelain`
Expected: empty output (pytest may create `backend/hireiq.db`, `backend/uploads/`, `.pytest_cache`, `.ruff_cache` — these are already gitignored; if `git status --porcelain` shows anything else, stop and investigate).

---

## Handover

- **Approach:** Fix the emptiness check in the upload route only: `if text.strip():` instead of `if text:`, so whitespace-only TXT falls into the "no text" branch and stores `extracted_text=None` (→ `text_length: 0`). Make the warning message content-type-aware: PDF keeps `"PDF contains no extractable text (is it a scan?)"`, non-PDF gets `"TXT file contains no text (only whitespace?)"`. The parser service stays untouched.
- **Key files:**
  - `backend/app/routers/resumes.py` — the only production file to modify (the `try` block in `upload_resume()`, around lines 81–88).
  - `backend/tests/test_issue_133_whitespace_only_txt.py` — new test file (content given verbatim in Task 1).
  - `docs/superpowers/specs/2026-12-14-whitespace-only-txt-resume-design.md` — the spec.
- **Test command:** `cd backend && python -m pytest -q` (expect 55 passed). New-file check: `cd backend && python -m pytest tests/test_issue_133_whitespace_only_txt.py -q`.
- **Lint command:** `cd backend && ruff check .` — must still report only the 10 pre-existing findings; do not fix them, do not introduce new ones.
- **Typecheck command:** none — the backend is plain Python with no typechecker configured; `ruff check .` is the only static check.
- **Baseline failures:** none in pytest (51 passed). Pre-existing: `ruff check .` from `backend/` reports 10 findings (I001, UP017, B008 ×4, ASYNC230, DTZ003) — these exist on `main` and are out of scope. Dependencies were installed via `pip install -r backend/requirements.txt` (venv at `/workspace/.venv`; activate with `source /workspace/.venv/bin/activate` or call `/workspace/.venv/bin/python -m pytest`).
- **Conventions:** test modules are docstring-first, named `test_issue_<N>_*.py`, and use the `reset_db` autouse fixture that monkeypatches `UPLOAD_DIR` to a tmp dir and creates/drops the schema (see `backend/tests/test_issue_119_empty_resume.py`). Commit messages follow `fix: ... #<issue>` / `feat: ... #<issue>` style (see `git log`). Run tests from `backend/`.
- **Risks / tricky spots:**
  - The `ruff` B008/I001 rules flag the FastAPI `File(...)`/`Depends(...)` defaults and import order throughout the repo — a brand-new test file written with imports in the existing repo style will trip I001, same as every other test file. Match the existing test files' import style (as in the verbatim content); do not "fix" it.
  - `_to_dict()` computes `text_length` from `resume.extracted_text`; storing `None` (not `""`) is what makes it 0. Don't store `""`.
  - The PDF warning string must stay byte-identical; an existing test and the frontend may rely on it.
- **Out of scope:** parser changes; DOCX handling; frontend changes; any DB backfill/migration for pre-existing whitespace-only rows; fixing pre-existing ruff findings.