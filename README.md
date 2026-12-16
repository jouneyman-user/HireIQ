# HireIQ

> A hiring intelligence platform that helps teams manage and augment recruitment workflows.
> FastAPI · SQLite · React 18 · TypeScript · Vite · GNU Make

---

## Quick Start

Three commands take you from a fresh clone to a fully running system:

```bash
make install   # Install Python + Node dependencies
make migrate   # Initialise the SQLite database (idempotent — safe to repeat)
make dev       # Start backend (port 8000) + frontend (port 5173) concurrently
```

Open **http://localhost:5173** in your browser. That's it.

---

## Useful commands

| Command        | What it does                         |
|----------------|--------------------------------------|
| make install   | Install Python + Node dependencies   |
| make migrate   | Initialise the SQLite database       |
| make dev       | Start backend and frontend together  |

---

## Prerequisites

| Tool | Minimum version | How to install |
|------|----------------|---------------|
| Python | 3.10 | [python.org](https://www.python.org/downloads/) or `pyenv install 3.10` |
| Node.js | 18 | [nodejs.org](https://nodejs.org/) or `nvm install 18` |
| npm | 8 | Bundled with Node.js |
| GNU Make | Any | macOS: `xcode-select --install` · Linux: `apt install make` · Windows: Git Bash |

Verify your environment:

```bash
python3 --version   # >= 3.10
node --version      # >= 18
npm --version       # >= 8
make --version
```

---

## Development Setup

### 1. Clone & install

```bash
git clone https://github.com/jouneyman-user/HireIQ.git
cd HireIQ
make install
```

### 2. Configure environment

```bash
cp backend/.env.example backend/.env
# Edit backend/.env if you need non-default values (defaults work out of the box)
```

### 3. Initialise the database

```bash
make migrate
```

Creates `backend/hireiq.db` and `backend/uploads/resumes/`. Safe to run multiple times — existing tables and directories are never dropped or recreated destructively.

### 4. Start development servers

```bash
make dev
```

| Service | URL |
|---------|-----|
| Frontend (React/Vite) | http://localhost:5173 |
| Backend API (FastAPI) | http://localhost:8000 |
| API docs (Swagger UI) | http://localhost:8000/docs |
| API docs (ReDoc) | http://localhost:8000/redoc |

**Note:** `Ctrl+C` stops the frontend (Vite). If uvicorn keeps running on port 8000, kill it:

```bash
kill $(lsof -ti:8000)
```

---

## Makefile Targets

```bash
make install        # pip install + npm install
make migrate        # Initialise SQLite schema
make dev            # Start backend + frontend in dev mode
make lint           # Run ruff (backend) + ESLint + tsc --noEmit (frontend)
make test           # Run pytest (backend) + vitest (frontend)
make test-backend   # Backend tests only
make test-frontend  # Frontend tests only
make help           # List all targets with descriptions
```

---

## Manual Setup (if Make is unavailable)

```bash
# Backend
cd backend
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python -m migrations.init_db
uvicorn app.main:app --reload --port 8000

# Frontend (second terminal)
cd frontend
npm install
npm run dev
```

---

## API Reference

> **Common response header:** every API response carries an `X-Request-ID` header. A valid client-supplied `X-Request-ID` (matching `^[A-Za-z0-9_-]{1,128}$`) is echoed back; otherwise a fresh UUID4 is generated. Route handlers can read the same value from `request.state.request_id`.

> **Common response header:** every API response carries `Cache-Control: no-store`, unless a route sets its own `Cache-Control` value, which is preserved.

### `GET /health`

Liveness probe. Returns HTTP 200 when the API is running.

**Request**

```
GET /health
```

**Response**

```json
{
  "status": "ok",
  "timestamp": "2026-05-14T12:00:00.000000+00:00"
}
```

| Field | Type | Description |
|-------|------|-------------|
| `status` | `string` | Always `"ok"` when the service is healthy |
| `timestamp` | `string` | ISO-8601 UTC timestamp of the response |

**From the browser / Vite proxy:**

```bash
curl http://localhost:5173/api/health
```

**Direct to FastAPI:**

```bash
curl http://localhost:8000/health
```

---

### `POST /resumes/`

Upload a candidate resume (PDF or DOCX, ≤ 10 MB, non-empty). Stores the file and persists metadata to SQLite. Text is extracted where possible and only its length is reported: a scanned PDF (or a TXT file containing only whitespace) still uploads with `201`, but reports `text_length: 0` and an `extraction_warning` in the response (e.g. `"PDF contains no extractable text (is it a scan?)"` / `"TXT file contains no text (only whitespace?)"`).

**Request** — `multipart/form-data`

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `candidate_name` | `string` | ✅ | Full name of the candidate |
| `candidate_email` | `string` | ✅ | Email address of the candidate |
| `file` | `file` | ✅ | PDF (`application/pdf`), DOCX or plain-text (`text/plain`) file |

**Response** — HTTP 201

```json
{
  "id": 1,
  "candidate_name": "Alice Smith",
  "candidate_email": "alice@example.com",
  "original_filename": "alice_cv.pdf",
  "stored_filename": "3f2e1a9b-8c74-4d01-a5e6-12abc3d45e67.pdf",
  "content_type": "application/pdf",
  "file_size_bytes": 102400,
  "uploaded_at": "2026-05-14T12:00:00"
}
```

**Error responses:** `415` unsupported file type · `413` file exceeds 10 MB

**Example:**

```bash
curl -F "candidate_name=Alice Smith" \
     -F "candidate_email=alice@example.com" \
     -F "file=@/path/to/resume.pdf" \
     http://localhost:8000/resumes/
```

---

### `GET /resumes/`

List all uploaded resumes, ordered newest-first.

**Response** — HTTP 200 — array of Resume objects (same shape as the `POST /resumes/` response, without `extraction_warning`)

```bash
curl http://localhost:8000/resumes/
```

---

### `GET /resumes/{id}`

Retrieve metadata for a single resume by ID.

**Response** — HTTP 200 Resume object · `404` if not found

```bash
curl http://localhost:8000/resumes/1
```

---

### `GET /metrics/overview`

Read-only hiring dashboard metrics (epic #64). All query parameters are optional.

**Request**

| Param | Type | Description |
|-------|------|-------------|
| `job_id` | `string` | Filter to one job, given either as an exact job title or an integer ID. Titles are matched first, so an all-digit title (e.g. `"2026"`) is never mistaken for an integer ID; the ID lookup is only a fallback when no title matches. Unknown job → `404`. |
| `from` | `date` | Only count stage transitions from this date (inclusive, `YYYY-MM-DD`). |
| `to` | `date` | Only count stage transitions up to and including this date (inclusive, `YYYY-MM-DD`). |

**Response** — HTTP 200

```json
{
  "open_jobs_count": 1,
  "active_candidates_count": 4,
  "interviews_this_week": 1,
  "offer_acceptance_rate": 0.5,
  "stages": [
    { "stage": "applied", "count": 1 },
    { "stage": "screening", "count": 1 }
  ],
  "avg_days_per_stage": [
    { "stage": "screening", "avg_days": 1.0 }
  ],
  "average_score_per_job": [
    { "job_id": 1, "job_title": "Senior Engineer", "candidates": 5, "avg_score": 4.0 }
  ]
}
```

| Field | Type | Description |
|-------|------|-------------|
| `open_jobs_count` | `integer` | Jobs with status `"open"` (not affected by `from`/`to`) |
| `active_candidates_count` | `integer` | Distinct candidates with an application in an active stage (`applied`, `screening`, `interview`, `offer`) |
| `interviews_this_week` | `integer` | Interviews scheduled for the current Monday–Sunday week (UTC), excluding `cancelled` ones (not affected by `from`/`to`) |
| `offer_acceptance_rate` | `number \| null` | Fraction (0–1, 3 decimals) of applications that ever reached the `offer` stage and are now `hired`; `null` when no application has ever reached `offer` |
| `stages` | `array` | Application counts per stage, in pipeline order `applied → screening → interview → offer → hired → rejected` (stages with no applications omitted) |
| `avg_days_per_stage` | `array` | Average days spent in each destination stage (2 decimals), computed from stage-change history within the `from`/`to` window |
| `average_score_per_job` | `array` | Per job (id order): application count and mean submitted scorecard score (2 decimals, `null` when the job has no submitted scorecards) |

**Error responses:** `404` unknown `job_id` (id or title) · `422` invalid `from`/`to` date

An empty database returns HTTP 200 with `0` counts, `offer_acceptance_rate: null` and empty lists.

**Example:**

```bash
curl "http://localhost:8000/metrics/overview"
curl "http://localhost:8000/metrics/overview?job_id=Senior%20Engineer&from=2026-12-01&to=2026-12-31"
```

---

## Project Structure

```
HireIQ/
├── backend/                    # FastAPI application (Python)
│   ├── app/
│   │   ├── main.py             # App factory: FastAPI instance + middleware + routers
│   │   ├── database.py         # SQLAlchemy engine, SessionLocal, Base
│   │   ├── models/
│   │   │   └── resume.py       # Resume SQLAlchemy model
│   │   └── routers/
│   │       ├── health.py       # GET /health
│   │       ├── resumes.py      # POST/GET /resumes/ + GET /resumes/{id}
│   │       └── metrics.py      # GET /metrics/overview
│   ├── migrations/
│   │   └── init_db.py          # Idempotent DB initialisation + creates uploads/
│   ├── uploads/                # Gitignored — created automatically by `make migrate`
│   │   └── resumes/            # UUID-named PDF/DOCX files
│   ├── tests/
│   │   ├── test_health.py
│   │   ├── test_resumes.py
│   │   ├── test_metrics.py
│   │   ├── test_request_id.py
│   │   └── test_cache_control.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/                   # React + TypeScript + Vite
│   ├── src/
│   │   ├── main.tsx            # React entry point
│   │   ├── App.tsx             # Root component — resume upload + list
│   │   └── components/
│   │       ├── ResumeUpload.tsx # Drag-and-drop upload form
│   │       └── ResumeList.tsx  # Tabular resume list
│   ├── vite.config.ts          # Proxy: /api/* → localhost:8000
│   └── package.json
├── docs/superpowers/specs/     # Technical specs per milestone
├── Makefile
├── CONSTITUTION.md             # Governing principles — read before changing anything
├── ARCHITECTURE.md             # System design and module map
├── CODE_REVIEW.md              # Review standards and merge criteria
├── UNIT_TESTING.md             # Testing philosophy and patterns
├── DEPLOYMENT.md               # Full deployment guide and runbook
├── SECURITY.md                 # Threat model and security controls
├── VERSION_MANAGEMENT.md       # Versioning and release process
└── AGENTS.md                   # AI agent onboarding — read this first
```

---

## Environment Variables

Documented in `backend/.env.example`. Copy to `backend/.env` to override:

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite:///./hireiq.db` | SQLAlchemy database URL. Path is relative to `backend/`. |

**Never commit `backend/.env`.** It is gitignored. Only `.env.example` is committed.

> **Note:** `backend/uploads/` is also gitignored. It is created automatically by `make migrate`. Do not commit uploaded files.

---

## Running Tests

```bash
# All tests
make test

# Backend only
cd backend && pytest

# Backend with coverage
cd backend && pytest --cov=app --cov-report=term-missing

# Frontend only
cd frontend && npm test

# Frontend with coverage
cd frontend && npm run test:coverage
```

Coverage threshold: **80%** on both backend and frontend. See [`UNIT_TESTING.md`](./UNIT_TESTING.md) for patterns and conventions.

---

## Contributing

Before writing any code, read:

1. **[`AGENTS.md`](./AGENTS.md)** — start here (AI agents and humans alike)
2. **[`CONSTITUTION.md`](./CONSTITUTION.md)** — non-negotiable principles
3. **[`ARCHITECTURE.md`](./ARCHITECTURE.md)** — module boundaries and data flow
4. **[`CODE_REVIEW.md`](./CODE_REVIEW.md)** — what reviewers check and merge criteria

### Branch naming

```
{github-username}/{issue-key}/{description}_{unix-timestamp}

Example: jouneyman-user/hireiq#5/add-candidate-model_1778700000
```

### Commit format

[Conventional Commits](https://www.conventionalcommits.org/):

```
feat(candidates): add list endpoint
fix(db): correct SQLite threading flag
docs: update setup instructions
test(health): add edge case for timestamp
```

### Opening a PR

Complete the author checklist in [`CODE_REVIEW.md`](./CODE_REVIEW.md) before requesting review. All CI checks (lint + tests + coverage) must pass.

---

## Documentation

| Document | Purpose |
|----------|---------|
| [`CONSTITUTION.md`](./CONSTITUTION.md) | Core principles every change must follow |
| [`ARCHITECTURE.md`](./ARCHITECTURE.md) | Tech stack, directory structure, module map, Mermaid diagrams |
| [`CODE_REVIEW.md`](./CODE_REVIEW.md) | Author + reviewer checklists, merge criteria, red flags |
| [`UNIT_TESTING.md`](./UNIT_TESTING.md) | Test patterns for pytest and Vitest, mocking strategy, coverage standards |
| [`DEPLOYMENT.md`](./DEPLOYMENT.md) | Local setup, build process, health checks, common issue runbook |
| [`SECURITY.md`](./SECURITY.md) | Threat model, secrets management, CORS policy, AI-specific risks |
| [`VERSION_MANAGEMENT.md`](./VERSION_MANAGEMENT.md) | SemVer, branching, conventional commits, release process |
| [`AGENTS.md`](./AGENTS.md) | AI agent onboarding — read before writing any code |

---

## Milestone Status

| Milestone | Description | Status |
|-----------|-------------|--------|
| **M1** | Foundation scaffold — FastAPI + SQLite + React monorepo | ✅ Complete |
| **M2** | Resume upload — PDF/DOCX/TXT upload, local storage, metadata list | ✅ Complete |
| M3+ | Authentication, AI parsing, production infra, Alembic migrations, CI/CD | Planned |

---

*HireIQ — Milestone 2 · 2026*
e | Description | Status |
|-----------|-------------|--------|
| **M1** | Foundation scaffold — FastAPI + SQLite + React monorepo | ✅ Complete |
| **M2** | Resume upload — PDF/DOCX upload, local storage, metadata list | ✅ Complete |
| M3+ | Authentication, AI parsing, production infra, Alembic migrations, CI/CD | Planned |

---

*HireIQ — Milestone 2 · 2026*
