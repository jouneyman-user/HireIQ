# Spec — POST /generate accepts key_skills that are only blank strings (#135)

## Goal

Make `POST /generate/` reject `key_skills` lists whose entries are all blank or
whitespace-only strings with a 422, before the Claude AI call is made — the same
behaviour as when `key_skills` is an empty list. Trimmed entries must be passed
to the AI call so skills like `" Python "` arrive clean.

## Context

- Ticket: https://github.com/jouneyman-user/HireIQ/issues/135 (`type: bug`,
  `backend`, `priority: P2`, `points: 1`, `status: in-review`).
- Triage comment: trim entries; reject a list whose non-empty-after-strip
  result is empty with a 422.
- Bug-repro comment: reproduced with `"key_skills": ["", "   "]` — the request
  goes on to `generate_interview_questions`. Likely cause identified at
  `backend/app/routers/generate.py:51` — the check `if not payload.key_skills:`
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
  - Existing tests: `backend/tests/test_generate.py` (422 cases), plus
    per-issue repro test files (`test_issue_119_empty_resume.py`,
    `test_issue_133_whitespace_only_txt.py`).
- Stack: FastAPI + Pydantic v2 (requirements pin `fastapi>=0.111`), pytest,
  ruff. Tests run from `backend/` with `pytest`.
- Baseline re-verified 2026-12-14 (this planning pass, fresh venv,
  `main` @ 304793a): **all 58 backend tests pass** — the 55 originally
  reported plus the 3 tests added by the earlier fix commits for this very
  ticket (`b217234` fix, `b8cea9e` tests). `ruff check .` from `backend/`
  reports 10 pre-existing errors in other files (database.py, health.py,
  resumes.py, init_db.py) — none in generate.py.

> **Important current state:** the fix and the spec/plan for this ticket were
> already implemented and merged onto `main` in a previous workflow run
> (commits `60758de` docs, `b217234` fix, `b8cea9e` tests; the ticket is
> labelled `status: in-review`). On the current `main` the bug is **already
> fixed**: `GenerateRequest` carries a `validate_key_skills` field validator,
> the repro file `backend/tests/test_issue_135_blank_key_skills.py` exists
> with 3 passing tests, and the full suite is green. This spec is
> re-committed so a reviewer/implementer can see the complete, self-contained
> design; see "Decisions" for how the already-shipped implementation is
> treated.

## Decisions

- **The fix is already on `main`. What should the implementer do?** →
  Reconcile the plan against current `main` and execute only what is missing;
  as of the re-verification above, nothing is missing, so the plan is a
  verify-only pass (run the repro tests, lint, full suite) and the ticket is
  ready to move on (review/merge the existing PR `feat/135-...` branch or
  close the ticket). Reason: re-implementing an already-merged fix would
  produce duplicate commits; the ticket's acceptance criteria are verifiably
  met by the existing code and tests.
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
  dead-but-harmless defensive code. Decision: keep it — smallest diff, zero
  risk. (Alternative: remove it; recorded as out-of-scope simplification the
  reviewer may prefer.)
- **Add one test file or extend test_generate.py?** → Add
  `backend/tests/test_issue_135_blank_key_skills.py` exactly as provided in
  the bug-repro comment, plus two small extra tests (mixed list passes and
  skills arrive trimmed; single blank entry) to lock in the trim behaviour.
  Reason: the repro comment supplies that file; repo convention is one
  `test_issue_<N>_*.py` per bug.
- **Fix other whitespace gaps?** → No. YAGNI; the ticket is about
  `key_skills` only. Other fields already check `.strip()` in the route.

## Approaches considered

1. **Pydantic model validator on `GenerateRequest`** (chosen — already
   implemented on `main`): a `@field_validator("key_skills")` that strips and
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

In `backend/app/routers/generate.py` (as it exists on `main` today):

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

Test-first (already completed on `main`; the plan re-verifies it):
`backend/tests/test_issue_135_blank_key_skills.py` contains exactly the test
from the bug-repro comment (expects 422, expects the mocked
`generate_interview_questions` not to be called) plus two regression tests.

Extra regression tests in the same file:
- `key_skills: ["  "]` (single blank entry) → 422.
- `key_skills: [" Python ", "   ", "FastAPI"]` → 200 and the mocked service is
  called with `key_skills=["Python", "FastAPI"]` (trim + drop blanks).

Commands (run from `backend/`):
- `pytest tests/test_issue_135_blank_key_skills.py -q` — 3 passed.
- `pytest -q` — all tests pass (58 on current `main`).
- `ruff check app/routers/generate.py tests/test_issue_135_blank_key_skills.py`
  — clean for these files (10 pre-existing errors elsewhere are not ours).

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
- The ticket carries `status: in-review` and the fix is already merged to
  `main`; a human should confirm whether the remaining step is reviewing/merging
  the PR branch `feat/135-post-generate-accepts-key-skills-that-ar` (which
  currently only differs from `main` in CHANGELOG.md/README.md) or simply
  closing the ticket.
- Should `resume_text` / `job_title` / `seniority_level` validation move into
  the schema for consistency? Not done here (YAGNI), but worth a follow-up
  decision by a maintainer.
