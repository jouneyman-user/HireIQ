# Resume text extraction — design (epic #40)

## Goal

Extract plain text from an uploaded resume (PDF or TXT) and store it with the
upload record, so the AI question-generation features can use the candidate's
actual experience.

## Context

Issue #40 (epic): "Resume text extraction — extract and store text from
uploaded PDF/TXT". The upload endpoint (PR #11) stores raw bytes to
`backend/uploads/resumes/<uuid>.<ext>` but never extracts text. The epic is
split into #67 (parser service) and #68 (store on upload); both are open and
`status: ready-for-agent` / `status: blocked` respectively, so this run
implements the epic's full design in one PR against issue #40 (the ticket's
"Definition of Done" says "One PR per issue" and "PR title starts with `#40:`"
— see Decisions).

Today:

- `backend/app/models/resume.py` — `Resume` has no column for extracted text.
- `backend/app/routers/resumes.py` — `upload_resume` writes bytes only and
  returns the ORM object; `list_resumes` / `get_resume` also return ORM objects.
- `backend/migrations/init_db.py` — only `Base.metadata.create_all`.
- `backend/requirements.txt` — no PDF text library.
- An unmerged backup branch held an earlier `resume_parser.py` built on a
  separate `Candidate` model; that model must **not** come back (epic note).

Baseline (recorded before changes): `make test-backend` → 32 passed, 0 failed.
`make test-frontend` → 43 passed. `make lint` → backend `ruff check .` already
reports 10 pre-existing errors in files this ticket touches
(`app/database.py`, `app/routers/health.py`, `app/routers/resumes.py`,
`migrations/init_db.py`); frontend lint and tests pass.

## Decisions

| # | Question | Decision | Reason |
|---|----------|----------|--------|
| 1 | Work on the epic #40 or its sub-issues #67/#68? | Implement the epic's full design in one branch/PR titled `#40:`, closing #40. | The run was dispatched for issue #40; the ticket's DoD pins the PR title/body format and "One PR per issue; do not open a separate spec-only PR". #67 and #68 describe the same work as two slices; a single PR satisfies both acceptance-criteria sets and the maintainer can still link the sub-issues. |
| 2 | Accept `.txt` uploads or only parse them when content type is `text/plain`? | Add `text/plain` to `ALLOWED_TYPES` and accept `.txt` files. | The ACs require ".txt upload stores its contents" and "unit tests for extract_text (… txt …)". Without allowing the type, the txt path is unreachable from the API. Existing test `test_upload_rejects_invalid_type` uses a `.txt` named `text/plain` file — that test must change (recorded in plan). |
| 3 | Where does `ResumeParseError` live? | In `backend/app/services/resume_parser.py`, raised on unreadable bytes / unparseable PDF; empty-but-valid PDFs return `""` (no error). | #67 spec: "Raise `ResumeParseError` on unreadable bytes"; "A scanned/empty PDF returns `\"\"`". |
| 4 | What does the upload endpoint do on extraction failure or empty text? | Still save the upload, return 201, and include `"extraction_warning": "<reason>"` in the response body (epic item 5). | Exact epic wording. |
| 5 | Do list/detail responses include the full text? | No — expose only `text_length` (epic item 6). | Epic explicit: "Expose `extracted_text` length (not the full text)". Prevents leaking full resume text and keeps payloads small. |
| 6 | How do uploads persist `extracted_text` given ORM-object returns? | Serialise each `Resume` to a dict via a small `_to_dict` helper that omits `extracted_text` and adds `text_length`; the upload response additionally includes `extraction_warning` when set. | Response must contain `text_length` and never the raw column; a dict is the simplest explicit boundary. |
| 7 | Migration idempotency | `init_db.py` runs `create_all` first, then checks `PRAGMA table_info(resumes)` and issues `ALTER TABLE resumes ADD COLUMN extracted_text TEXT` if the column is missing; wrapped so it can run twice safely. | AC: "Running `make migrate` on an existing DB adds the column without data loss"; #68: "make migrate twice … is safe". |
| 8 | PDF library | `pdfplumber` (pinned `pdfplumber>=0.11.0` in requirements.txt). | Epic item 3 names it explicitly. |
| 9 | Pre-existing ruff errors | Leave them (out of scope); keep new/edited code lint-clean where practical. B008 on FastAPI defaults is a config question for the maintainer. | "Do not fix baseline failures unless the ticket asks." |
| 10 | DOCX uploads | Unchanged: still accepted, no text extraction (`extracted_text` stays NULL, no warning). | Out of scope per epic ("DOCX support"). |

## Approaches considered

1. **One PR implementing the full epic (chosen).** Matches the ticket's DoD
   (PR title `#40:`, `Closes #40`, one PR per issue) and ships a working
   end-to-end slice. Trades off: bigger diff than a sub-issue slice.
2. Two PRs mirroring #67/#68. Cleaner per-slice reviews, but the run is for
   #40 and the DoD forbids extra PRs for this ticket; the sub-issues would
   need manual bookkeeping afterwards.
3. Extract text lazily on question generation (no new column). Rejected: the
   ticket explicitly asks for the column + migration, and extraction cost
   should not land on the AI request path.

## Design

### New module `backend/app/services/resume_parser.py`

```python
class ResumeParseError(Exception): ...

def extract_text(contents: bytes, content_type: str) -> str
```

- `application/pdf` → `pdfplumber.open(io.BytesIO(contents))`; join
  `page.extract_text()` results (`""` for pages without text) with `"\n"`.
  Unreadable/corrupt bytes raise `ResumeParseError`.
- `text/plain` → decode UTF-8, falling back to latin-1.
- Any other content type → raise `ResumeParseError`.

### Model `backend/app/models/resume.py`

`extracted_text = Column(Text, nullable=True)`.

### Router `backend/app/routers/resumes.py`

- `text/plain` added to `ALLOWED_TYPES`.
- After writing the file, attempt extraction inside
  `try/except (ResumeParseError, Exception)`; on failure set
  `extraction_warning = str(reason)` and leave `extracted_text` NULL. On empty
  string, `extraction_warning = "PDF contains no extractable text (is it a scan?)"`
  and `extracted_text` stays NULL.
- `_to_dict(resume, extraction_warning=None)` builds the response: all columns
  except `extracted_text`, plus `text_length` (0 when NULL), plus
  `extraction_warning` when provided. Upload response includes the warning
  when set; list/detail responses never include the warning (it is a transient
  upload-time signal).

### Migration `backend/migrations/init_db.py`

After `create_all`, add a module-level `add_missing_columns(bind)` helper that
runs the idempotent `ALTER TABLE` when `extracted_text` is absent; callable
from tests and safe to run twice.

## Testing

- `backend/tests/test_resume_parser.py` — unit tests for `extract_text`:
  text PDF (fixture generated in-test with pdfplumber-compatible writer or a
  tiny hand-built PDF — see plan), txt UTF-8, txt latin-1, empty scanned PDF
  returns `""`, corrupt bytes raise `ResumeParseError`, unsupported type raises.
  Fixture files under `backend/tests/fixtures/`.
- `backend/tests/test_resumes.py` — route tests: txt upload 201 persists text
  (verify via DB query), scanned/empty PDF 201 with `extraction_warning`,
  list/detail responses contain `text_length` and not `extracted_text`;
  update `test_upload_rejects_invalid_type` to use a genuinely unsupported
  type (e.g. `image/png`).
- `backend/tests/test_init_db.py` — migration idempotency: create table
  without the column, run `add_missing_columns` twice, column exists,
  pre-existing rows intact.

## Out of scope

DOCX text extraction, OCR, async/background extraction, frontend display of
`text_length`, fixing pre-existing ruff errors.

## Open questions

- Should sub-issues #67/#68 be closed by this PR or tracked separately?
  (The single-PR decision covers both; maintainer may close them manually.)
- `extraction_warning` for empty text has an invented wording — trivial to
  change if reviewers prefer other copy.