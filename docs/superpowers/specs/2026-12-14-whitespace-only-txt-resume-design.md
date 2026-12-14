# Spec — #133: A TXT resume with only blank lines is saved as if it had text

## Goal

Treat a `text/plain` resume whose content is only whitespace (spaces, newlines)
as having **no text**: the upload still succeeds with 201, but `text_length`
must be `0` and the response must carry an `extraction_warning` — the same
behaviour a scanned (text-less) PDF already gets.

## Context

- Ticket: https://github.com/jouneyman-user/HireIQ/issues/133 (`type: bug`,
  `backend`, `priority: P2`, `points: 1`, `status: ready-for-agent`).
  Reporter: regojoyson.
- Repro comment on the ticket confirms the bug and ships the exact failing
  test file: `backend/tests/test_issue_133_whitespace_only_txt.py` (two tests:
  `text_length == 0`, and `"extraction_warning" in data`).
- Relevant code:
  - `backend/app/routers/resumes.py` — `upload_resume()` (~line 84) does
    `if text:` on the result of `extract_text(...)`. A whitespace-only string
    like `"   \n\n  "` is truthy, so it is stored as `extracted_text` and the
    `else` branch that sets `extraction_warning` never runs.
  - `backend/app/services/resume_parser.py` — `_decode_text()` (lines 53–58)
    decodes bytes to `str` and returns it verbatim; no stripping.
  - The existing warning message in the route is PDF-specific:
    `"PDF contains no extractable text (is it a scan?)"` (repro comment notes
    a fix "may also want a content-type-aware message").
- Related history: #119 (0-byte empty file → 422) is similar in spirit but a
  distinct case; #40 / PR #118 built the extraction + warning behaviour this
  refines. Related specs already in the repo:
  `docs/superpowers/specs/2026-12-11-resume-text-extraction-design.md`.
- Baseline (verified before this spec was written): `python -m pytest -q`
  from `backend/` → **51 passed, 0 failures**. `ruff check .` from `backend/`
  → 10 pre-existing errors (I001, UP017, B008, ASYNC230, DTZ003) — none in
  the code this fix touches; do not fix them, do not make it worse.

## Decisions

1. **Where to strip — route or parser?**
   Decision: in the route (`backend/app/routers/resumes.py`), change
   `if text:` to `if text.strip():`.
   Reason: `extract_text()` is a pure "bytes → text" conversion; its contract
   is documented as returning the file's text (empty string for text-less
   PDFs). Stripping there would change the documented parser behaviour and
   touch its existing unit-test contract for all callers. The route is where
   the emptiness decision (store vs. warn) lives, so the emptiness check
   belongs there. Smallest and most reversible change; matches the bug-repro
   comment's first suggestion.

2. **Should `_decode_text` also strip?**
   Decision: no.
   Reason: YAGNI — the route-side check fully fixes the reported behaviour,
   and leaving the parser untouched keeps its unit tests and documented
   contract valid. (Alternative was rejected; see Approaches.)

3. **Warning message wording.**
   Decision: keep the existing PDF message for PDFs, and add a separate
   message for TXT: `"TXT file contains no text (only whitespace?)"`.
   Implemented by branching on `file.content_type` in the route's `else`
   branch.
   Reason: the repro comment explicitly flags that the current message is
   PDF-specific and "a fix may also want a content-type-aware message". The
   failing tests only assert that a warning exists, but leaving
   "PDF contains no extractable text (is it a scan?)" on a TXT upload would
   be misleading to the user.

4. **What exactly counts as "no text"?**
   Decision: `text.strip()` (Python default whitespace: spaces, tabs,
   newlines, `\r`, unicode whitespace).
   Reason: matches the ticket's example (`"   \n\n  "`), is the idiomatic
   check, and needs no extra dependency or hand-rolled predicate.

5. **HTTP status for a whitespace-only upload.**
   Decision: keep 201 (success with a warning), not 4xx rejection.
   Reason: the ticket's expected behaviour says "text_length is 0 and the
   response carries an extraction_warning, as it does for a scanned PDF" —
   scanned PDFs upload with 201 + warning. Only truly empty (0-byte) uploads
   are rejected with 422 (#119), and whitespace-only files are not 0-byte.

6. **Does the stored text need migration/backfill for existing rows?**
   Decision: no backfill/migration.
   Reason: the ticket asks only for the upload path behaviour. Existing
   whitespace-only rows are not mentioned. (Recorded as an open question for
   the reviewer.)

7. **Test file content.**
   Decision: use the failing test file from the repro comment verbatim
   (`backend/tests/test_issue_133_whitespace_only_txt.py`), plus small
   additions only if needed (see Testing).
   Reason: the comment ships it as "the failing test"; reusing it verbatim
   keeps the acceptance criteria identical and reviewable against the ticket.

## Approaches considered

1. **Route-side `if text.strip():` + content-type-aware warning** (chosen).
   Two-line-ish change in `resumes.py`; parser untouched; no contract changes.
   Trade-off: any *future* caller of `extract_text` must also decide for
   itself what "empty" means — acceptable, there is exactly one caller today.

2. **Strip in `_decode_text` (parser returns `""` for whitespace-only TXT).**
   Makes every caller automatically see `""`, but silently alters the
   documented parser contract (bytes → the file's text), would need parser
   unit tests updated, and the route still needs its own fix for the PDF
   warning path anyway if messages become content-type-aware. Rejected:
   broader blast radius for the same outcome.

3. **Reject whitespace-only uploads with 422 (like 0-byte files).**
   Contradicts the ticket, which explicitly asks for the scanned-PDF
   behaviour (201 + warning). Rejected.

## Design

In `backend/app/routers/resumes.py`, inside the `try` block of
`upload_resume()`:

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

Notes:

- `text.strip()` is truthy for real text and falsy for `""` and
  whitespace-only strings; the `else` covers both scanned PDFs (`""`) and
  whitespace-only TXT.
- The PDF branch keeps the existing message unchanged, so
  `test_upload_scanned_pdf_returns_201_with_extraction_warning` in
  `tests/test_resumes.py` keeps passing without modification (it asserts only
  presence of the key, but stability of the message is nice).
- `_to_dict()` already computes `text_length` as
  `len(resume.extracted_text) if resume.extracted_text else 0`, so with
  `extracted_text=None` stored, `text_length` becomes `0` automatically — no
  change needed there.
- `extracted_text` stays `None` in the DB (not `""`), mirroring the scanned
  PDF path exactly.

## Testing

1. Add `backend/tests/test_issue_133_whitespace_only_txt.py` **verbatim**
   from the ticket's repro comment. Both tests must go from failing
   (`text_length` 7 ≠ 0; no warning) to passing.
2. Optionally (recommended, still minimal): extend the same file or
   `tests/test_resume_parser.py` with a parser-level unit test asserting
   `extract_text(b"   \n\n  ", "text/plain")` still returns the raw string —
   documents that the parser is unchanged and the fix is at the route. Only
   add this if it does not risk existing tests; it is a pure addition.
3. Regression: run the whole backend suite
   (`cd backend && python -m pytest -q`) — expect 53 passed (51 baseline +
   2 new), no failures.
4. Lint: `cd backend && ruff check .` must still show only the 10
   pre-existing errors (no new ones from the touched files).

## Out of scope

- Backfill/migration for existing DB rows with whitespace-only
  `extracted_text`.
- Changing the parser (`resume_parser.py`) or its documented contract.
- DOCX uploads (still unsupported by the parser — extraction raises
  `ResumeParseError`, which already surfaces as a warning).
- Frontend changes to surface `extraction_warning` differently.
- Fixing any of the 10 pre-existing `ruff` findings.

## Open questions (for the human reviewer — not reasons to stop)

- Should the TXT warning message wording be exactly
  `"TXT file contains no text (only whitespace?)"`, or does the team want a
  different string? The failing tests only require the key to exist.
- Should a content-type-aware message be extended to the generic
  `ResumeParseError` path too (e.g. DOCX warnings), or is the two-branch
  if/else above enough? Kept minimal per the ticket.
- Is a one-off backfill for already-uploaded whitespace-only TXT resumes
  desired? Not done here.