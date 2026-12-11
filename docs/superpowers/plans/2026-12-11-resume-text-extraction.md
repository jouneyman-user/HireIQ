# Resume text extraction implementation plan (#40)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extract plain text from uploaded resume files (PDF/TXT) and store it with the upload record, exposing `text_length` in API responses.

**Architecture:** New `resume_parser` service module turns bytes into text; the `Resume` model gains an `extracted_text` column; the upload router calls the parser and records an `extraction_warning` on failure/empty text; the migration adds the column idempotently.

**Tech Stack:** FastAPI, SQLAlchemy, SQLite, pdfplumber, pytest, ruff.

**Spec:** `docs/superpowers/specs/2026-12-11-resume-text-extraction-design.md`

## Global Constraints

- `pdfplumber>=0.11.0` is the only new dependency, added to `backend/requirements.txt`.
- Pages joined with `"\n"`; UTF-8 with latin-1 fallback for text files.
- `ResumeParseError` lives in `app/services/resume_parser.py`.
- API responses never include the full `extracted_text` — only `text_length`.
- DOCX behaviour unchanged (no extraction).
- Commands run from `backend/`: tests `pytest`, lint `ruff check .`.
- Pre-existing ruff errors (I001/UP017/B008/ASYNC230/DTZ003 baseline) are out of scope.

## Review Focus

- A `.txt` upload must be accepted and its exact bytes persisted as text (Task 3).
- A valid but empty/scanned PDF must still return 201 with `extraction_warning` and no stored text (Task 3).
- Corrupt bytes claiming to be a PDF must not crash the endpoint with a 500 (Task 3).
- `make migrate` on an existing DB must add the column without touching rows, twice (Task 2).
- List/detail responses must never leak `extracted_text` (Task 3).

---

### Task 1: Resume parser service

**Files:**
- Create: `backend/app/services/resume_parser.py`
- Create: `backend/tests/test_resume_parser.py`
- Create: `backend/tests/fixtures/resume_text.pdf`, `backend/tests/fixtures/resume_empty.pdf`, `backend/tests/fixtures/resume_latin1.txt`, `backend/tests/fixtures/resume_utf8.txt`
- Modify: `backend/requirements.txt`

**Interfaces:**
- Consumes: nothing
- Produces: `ResumeParseError(Exception)`; `extract_text(contents: bytes, content_type: str) -> str` — PDF page texts joined with `"\n"`, plain text decoded UTF-8→latin-1, `""` for text-less valid PDFs, raises `ResumeParseError` on unreadable bytes or unsupported content type.

- [ ] **Step 1: Add `pdfplumber>=0.11.0` to `backend/requirements.txt` and install it**
- [ ] **Step 2: Generate fixture files** — build `resume_text.pdf` and `resume_empty.pdf` with a throwaway script using `pdfplumber`-compatible tooling or a hand-written minimal PDF; copy UTF-8 and latin-1 txt fixtures into `backend/tests/fixtures/`. Verify with `python -c "import pdfplumber; print(pdfplumber.open('backend/tests/fixtures/resume_text.pdf').pages[0].extract_text())"`.
- [ ] **Step 3: Write failing tests** in `backend/tests/test_resume_parser.py`: text PDF returns its text; empty PDF returns `""`; UTF-8 txt returns content; latin-1 txt returns content; corrupt bytes raise `ResumeParseError`; `image/png` content type raises `ResumeParseError`.
- [ ] **Step 4: Run** `pytest tests/test_resume_parser.py -v` — expect FAIL (module missing).
- [ ] **Step 5: Implement** `backend/app/services/resume_parser.py` per spec Design section.
- [ ] **Step 6: Run** `pytest tests/test_resume_parser.py -v` — expect PASS.
- [ ] **Step 7: Commit** `feat: add resume parser service extracting text from PDF and TXT #40`

### Task 2: Resume model column + idempotent migration

**Files:**
- Modify: `backend/app/models/resume.py`
- Modify: `backend/migrations/init_db.py`
- Create: `backend/tests/test_init_db.py`

**Interfaces:**
- Consumes: nothing
- Produces: `Resume.extracted_text` (nullable `Text`); `migrations.init_db.add_missing_columns(bind) -> list[str]` — adds `extracted_text` to an existing `resumes` table if missing, returns names of columns added, safe to call twice.

- [ ] **Step 1: Write failing test** in `backend/tests/test_init_db.py`: create `resumes` table without `extracted_text` (raw SQL CREATE TABLE), insert a row, call `add_missing_columns(engine)`, assert column exists, row intact, second call adds nothing (returns `[]`).
- [ ] **Step 2: Run** `pytest tests/test_init_db.py -v` — expect FAIL.
- [ ] **Step 3: Implement** — add `extracted_text = Column(Text, nullable=True)` to `Resume`; add `add_missing_columns` helper and call it from the `__main__` block after `create_all`.
- [ ] **Step 4: Run** `pytest tests/test_init_db.py -v` — expect PASS.
- [ ] **Step 5: Commit** `feat: add extracted_text column with idempotent migration #40`

### Task 3: Wire extraction into the upload endpoint

**Files:**
- Modify: `backend/app/routers/resumes.py`
- Modify: `backend/tests/test_resumes.py`

**Interfaces:**
- Consumes: `extract_text` and `ResumeParseError` (Task 1); `Resume.extracted_text` (Task 2)
- Produces: upload response dict with all resume fields except `extracted_text`, plus `text_length` (int) and optional `extraction_warning` (str); list/detail responses include `text_length`, never `extracted_text`; `text/plain` accepted.

- [ ] **Step 1: Update failing tests** in `test_resumes.py`: change `test_upload_rejects_invalid_type` to a genuinely unsupported type (`image/png`); add tests — txt upload 201 persists text in DB and response has `text_length` without `extracted_text`; empty-text PDF upload 201 with `extraction_warning`; corrupt PDF upload 201 with `extraction_warning` (no 500); list/detail include `text_length`.
- [ ] **Step 2: Run** `pytest tests/test_resumes.py -v` — expect new tests FAIL.
- [ ] **Step 3: Implement** router changes: add `text/plain` to `ALLOWED_TYPES`; `_to_dict(resume, extraction_warning=None)` helper; try/except around `extract_text`; set warning on error/empty text; return dicts from all three endpoints.
- [ ] **Step 4: Run** `pytest tests/test_resumes.py -v` — expect PASS.
- [ ] **Step 5: Commit** `feat: extract and store resume text on upload #40`

### Task 4: Full verification

**Files:** none (run checks only)

- [ ] **Step 1:** `cd backend && pytest` — expect all pass.
- [ ] **Step 2:** `cd backend && ruff check .` — expect only the pre-existing baseline errors, none in new code beyond them.
- [ ] **Step 3:** `cd frontend && npm test` and `npm run lint` — expect unchanged passes.
- [ ] **Step 4:** `cd backend && python -m migrations.init_db` twice — expect "Database initialised." both times, no error.

---

## Handover

- **Approach:** single PR implementing epic #40 end to end (parser service, model column, migration, router wiring).
- **Key files:** `backend/app/services/resume_parser.py` (new), `backend/app/models/resume.py`, `backend/app/routers/resumes.py`, `backend/migrations/init_db.py`, `backend/requirements.txt`, `backend/tests/test_resume_parser.py` (new), `backend/tests/test_init_db.py` (new), `backend/tests/test_resumes.py`, `backend/tests/fixtures/`.
- **Commands:** from `backend/`: `pytest`, `ruff check .`, `python -m migrations.init_db`. From `frontend/`: `npm test`, `npm run lint`.
- **Baseline failures:** backend `ruff check .` has 10 pre-existing errors (I001 ×3, UP017, B008 ×4, ASYNC230, DTZ003) — leave them. `pytest` 32 passed, frontend 43 passed, frontend lint clean.
- **Conventions:** conventional commits; test-per-behaviour naming per `UNIT_TESTING.md`; no `Candidate` model revival.
- **Risks:** hand-built PDF fixtures may be fragile across pdfplumber versions — verify extraction output in-test rather than asserting exact fixture text where possible. Accepting `text/plain` changes existing API behaviour (previously 415) — intentional per spec Decision 2.
- **Out of scope:** DOCX extraction, OCR, background extraction, frontend changes, pre-existing lint errors.