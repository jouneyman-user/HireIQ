# Spec: GET /resumes/ accepts an optional limit (#145)

Date: 2026-12-14
Issue: jouneyman-user/HireIQ#145 — "GET /resumes/ accepts an optional limit"

## Goal

Add an optional `limit` query parameter to `GET /resumes/` so a client can
request only the newest N resumes. Behaviour:

- `GET /resumes/?limit=5` returns the 5 most recently uploaded resumes,
  newest first (same order as today).
- Without `limit`, the response is unchanged (all resumes).
- `limit` must be an integer between 1 and 100 inclusive; anything else
  (`0`, `-1`, `101`, non-numeric) returns HTTP 422.

## Context

- `backend/app/routers/resumes.py` defines `list_resumes()`, which queries
  all `Resume` rows ordered by `uploaded_at.desc()` and serialises each via
  `_to_dict()`.
- Existing tests live in `backend/tests/test_resumes.py` (pytest + FastAPI
  `TestClient`, `reset_db` fixture with a fresh schema per test).
- Stack: FastAPI + SQLAlchemy + SQLite. Verification commands: `make lint`
  and `make test` (or `cd backend && pytest` for backend only).
- Baseline (before this change): `pytest` in `backend/` → 58 passed,
  0 failed.

## Decisions

### Q: How should the `limit` parameter be validated and parsed?

Options considered:

1. **Typed FastAPI query parameter** — declare
   `limit: int | None = Query(None, ge=1, le=100)` and slice the query
   result in Python (or `.limit()` on the SQLAlchemy query). FastAPI
   automatically returns 422 for out-of-range or non-integer values, which is
   exactly the ticket's requirement, and the OpenAPI docs update for free.
2. **Manual validation** — accept `limit: str | None` and raise
   `HTTPException(422)` by hand. Works, but duplicates FastAPI's built-in
   behaviour and diverges from the framework-idiomatic pattern.
3. **Query-string middleware / custom dependency** — more infrastructure
   than a single endpoint needs.

**Decision:** Option 1. It is the smallest change, matches FastAPI
conventions, and its native 422 for invalid values is precisely the ticket's
Expected behaviour. Rejected alternative: manual validation (option 2), which
adds code without adding behaviour.

### Q: Apply the limit at the database or in Python?

**Decision:** `query.limit(limit)` on the SQLAlchemy query, combined with the
existing `order_by(Resume.uploaded_at.desc())`. Cheapest and clearest; result
ordering is unchanged from today.

### Q: What about non-integer values like `limit=abc`?

**Decision:** FastAPI returns 422 automatically for a typed `int` parameter.
No extra code needed; covered by tests per the ticket.

## Approaches considered

See Decisions above. Chosen: typed `Query` parameter with `ge=1, le=100` plus
SQLAlchemy `.limit()`.

## Design

In `backend/app/routers/resumes.py`:

```python
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile

@router.get("/")
def list_resumes(
    limit: int | None = Query(None, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Resume).order_by(Resume.uploaded_at.desc())
    if limit is not None:
        query = query.limit(limit)
    resumes = query.all()
    return [_to_dict(resume) for resume in resumes]
```

- No change to the response shape (a list of resume dicts).
- No change when `limit` is omitted.
- Invalid values (`0`, `-1`, `101`, `"abc"`) → 422 via FastAPI validation.

## Testing

Backend tests in `backend/tests/test_resumes.py` (append to the existing
list tests), covering:

1. No `limit` → all resumes, unchanged order (existing test stays green).
2. Valid `limit=2` with 3 resumes → 2 newest, newest first.
3. `limit` larger than the number of resumes → all resumes returned.
4. `limit=0` → 422.
5. `limit=-1` → 422.
6. `limit=101` → 422.
7. `limit=abc` (non-numeric) → 422.

Run: `cd backend && pytest` — expect all tests to pass (58 baseline + new).

## Out of scope

- Pagination (offset/cursor), sort-order parameters.
- Frontend changes (no UI currently consumes `/resumes/`).
- Persisting or caching limits; auth.

## Open questions

None — the ticket fully specifies the behaviour.