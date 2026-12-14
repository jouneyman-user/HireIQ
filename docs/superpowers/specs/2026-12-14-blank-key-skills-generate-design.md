# Spec — POST /generate accepts key_skills that are only blank strings (#135)

## Goal

Make `POST /generate/` reject `key_skills` lists whose entries are all blank or
whitespace-only strings with a 422, before the Claude AI call is made — the same
behaviour as when `key_skills` is an empty list. Trimmed entries must be passed
to the AI call so skills like `" Python "` arrive clean.

## Context

- Ticket: https://github.com/jouneyman-user/HireIQ/issues/135 (`type: bug`,
  `backend`, `priority: P2`, `points: 1`, `status: ready-for-agent`).
- Triage comment: trim entries; reject a list whose non-empty-after-strip
  result is empty with a 422.
- Bug-repro comment: reproduced with `"key_skills": ["", "   "]` — the request
  goes on to `generate_interview_questions`. Likely cause identified at
  `backend/app/routers/generate.py` — the check `if not payload.key_skills:`
  only tests list truthiness; a non-empty list of blank strings is truthy.
  The comment also supplies the failing test to add:
  `backend/tests/test_issue_135_blank_key_skills.py`.
- Relevant code:
  - `backend/app/routers/generate.py` — `GenerateRequest` model
    (`key_skills: list[str]`) and the `generate_questions` endpoint, which
    raises 422 for blank `resume_text` / `job_title` / `seniority_level`
    (each via `.strip()`) and for an empty `key_skills` list.
  - `backend/app/services/claude_service.py` — `generate_interview_questions`
    joins `key_skills` with `", "` for the prompt; blank entries would
    produce empty gaps in the prompt.
  - Existing tests: `backend/tests/test_generate.py` (422 cases at lines
    ~99–133), plus per-issue repro test files
    (`test_issue_119_empty_resume.py`, `test_issue_133_whitespace_only_txt.py`).
- Stack: FastAPI + Pydantic v2 (2.x installed; requirements pin `fastapi>=0.111`),
  pytest, ruff. Tests run from `backend/` with `pytest`.
- Baseline: all 55 backend tests pass (verified 2026-12-14 with a fresh venv).
  `ruff check .` from `backend/` reports 10 pre-existing errors in other files
  (database.py, health.py, resumes.py, init_db.py) — none in generate.py.

## Decisions

- **Where to validate?** → In the `GenerateRequest` Pydantic model, not the
  route body. Reason: FastAPI/Pydantic turn a model validation failure into a
  422 automatically; the existing endpoint raises 422 via `HTTPException` for
  other blank fields, but validating in the model also lets us clean the data
  (trim) in one place, and the bug report explicitly says "strip/validate
  entries in the request schema". A route-body check alone would work but the
  trim + reject belong together in the schema.
- **Trim or reject blank entries individually?** → Trim every entry
  (`.strip()`), drop entries that end up empty, then reject with 422 if the
  remaining list is empty. Reason: triage comment asks for exactly this
  ("trim entries, reject lists whose non-empty-after-strip result is empty");
  mixed lists like `["Python", "  "]` should pass with `["Python"]`, and
  passing padded skills like `" Python "` through trimmed matches the ticket's
  intent that blank entries "do not count as skills".
- **Exact 422 behaviour and message?** → Keep the existing message style:
  422 with `key_skills must contain at least one entry.` for the all-blank
  case. Reason: the ticket says "422 ... the same as when key_skills is an
  empty list"; the empty-list path already returns that message. Implementation
  detail: raise it from the model validator with the same text. (FastAPI wraps
  model errors as `{"detail": [...]}` rather than `{"detail": "..."}`; the
  tests assert only the status code and that the mock was not called, so this
  is acceptable. The route's existing `HTTPException` checks for other fields
  are unchanged.)
- **Keep the route-level `if not payload.key_skills` check?** → Yes, it becomes
  dead-but-harmless defensive code, but the implementer may remove it if the
  trimmed list is guaranteed non-empty by the validator. Decision: keep it —
  smallest diff, zero risk. (Alternative: remove it; recorded as out-of-scope
  simplification the reviewer may prefer.)
- **Add one test file or extend test_generate.py?** → Add
  `backend/tests/test_issue_135_blank_key_skills.py` exactly as provided in
  the bug-repro comment, plus two small extra tests (mixed list passes and
  skills arrive trimmed; all-blank-only single entry) to lock in the trim
  behaviour. Reason: the repro comment supplies that file; repo convention is
  one `test_issue_<N>_*.py` per bug.
- **Fix other whitespace gaps?** → No. YAGNI; the ticket is about
  `key_skills` only. Other fields already check `.strip()` in the route.

## Approaches considered

1. **Pydantic model validator on `GenerateRequest`** (chosen): a
   `@field_validator("key_skills")` (or `@model_validator`) that strips and
   filters entries and raises `ValueError` when the result is empty. FastAPI
   converts it to 422 automatically; the trimmed list is what the route passes
   to the service. Smallest change, single source of truth, matches "validate
   in the request schema" from triage.
2. **Route-body check only**: replace `if not payload.key_skills:` with
   `if not any(s.strip() for s in payload.key_skills):` in the endpoint.
   Works and is a two-line diff, but the raw (untrimmed) skills would still
   reach the AI call, and validation logic stays split between the model and
   the route.
3. **Service-level validation**: move the check into
   `claude_service.generate_interview_questions`. Rejected: wrong layer — the
   API contract (422 before the AI call) belongs at the request boundary, and
   the service is also mocked in tests.

Chosen: **1**, because it trims *and* rejects in one place, the ticket asks for
schema-level validation, and it keeps the route unchanged except that the
cleaned data now flows through.

## Design

In `backend/app/routers/generate.py`:

```python
from pydantic import BaseModel, field_validator

class GenerateRequest(BaseModel):
    resume_text: str
    job_title: str
    seniority_level: str
    key_skills: list[str]

    @field_validator("key_skills")
    @classmethod
    def validate_key_skills(cls, v: list[str]) -> list[str]:
        cleaned = [s.strip() for s in v if s.strip()]
        if not cleaned:
            raise ValueError("key_skills must contain at least one entry.")
        return cleaned
```

The route body keeps its existing checks (the `key_skills` one now simply
never triggers, a harmless defensive belt). The service call receives the
trimmed, filtered list unchanged in structure.

## Testing

Test-first: create `backend/tests/test_issue_135_blank_key_skills.py` with
exactly the test from the bug-repro comment (expects 422, expects the mocked
`generate_interview_questions` not to be called), confirm it fails against
current code, then implement the validator, confirm the repro passes and the
full backend suite passes.

Extra regression tests added to the same new file:
- `key_skills: ["Python", "   "]` → 200 and the mocked service is called with
  `key_skills=["Python"]` (trim + drop blanks).
- `key_skills: ["  "]` (single blank entry) → 422.

Commands (run from `backend/`):
- `pytest tests/test_issue_135_blank_key_skills.py -q` — pass after fix, fail before.
- `pytest -q` — all tests pass (55 baseline + 3 new = 58).
- `ruff check app/routers/generate.py` — clean for this file (pre-existing
  errors elsewhere are not ours to fix).

## Out of scope

- Removing the now-dead `if not payload.key_skills:` route check (reviewer may
  prefer; left in to keep the diff minimal).
- Fixing the 10 pre-existing ruff errors in other backend files.
- Stricter key_skills rules (max count, per-entry length, duplicate removal).
- Any frontend changes.

## Open questions

- The 422 response body for model-validator failures is `{"detail": [ {…msg} ]}`
  (Pydantic envelope) rather than the plain string the route's `HTTPException`s
  return. Confirm this is acceptable for API consumers, or whether the ticket
  wants the route-level `HTTPException` message shape preserved (would require
  approach 2 instead).
- Should `resume_text` / `job_title` / `seniority_level` validation move into
  the schema for consistency? Not done here (YAGNI), but worth a follow-up
  decision by a maintainer.