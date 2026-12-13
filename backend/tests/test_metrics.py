"""Tests for the GET /metrics/overview endpoint."""
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import Base, SessionLocal, engine
from app.main import app
from app.models.application import Application
from app.models.candidate import Candidate
from app.models.interview import Interview
from app.models.job_opening import JobOpening
from app.models.scorecard import Scorecard
from app.models.stage_change import StageChange
from app.routers import metrics as metrics_module

client = TestClient(app)

# Wednesday mid-week, tz-aware; tests override the metrics._now dependency with it.
FIXTURE_NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def reset_db():
    """Fresh DB schema per test; clear dependency overrides afterwards."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    app.dependency_overrides.clear()


def _seed_fixture(db: Session, now: datetime) -> None:
    """Seed a hand-computed fixture dataset (values pinned in the plan, Task 2)."""
    # Monday 00:00 of the week containing `now`.
    week_start = (now - timedelta(days=now.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    # Jobs: A open, B closed → open_jobs_count = 1.
    job_a = JobOpening(id=1, title="Senior Engineer", status="open")
    job_b = JobOpening(id=2, title="Data Analyst", status="closed")
    db.add_all([job_a, job_b])

    # Candidates 1–6, one application each.
    candidates = [Candidate(id=i, full_name=f"Candidate {i}") for i in range(1, 7)]
    db.add_all(candidates)

    # Applications: a1 applied, a2 screening, a3 interview, a4 hired,
    # a5 rejected (job B), a6 offer. All job A except a5.
    applications = [
        Application(
            id=1,
            candidate_id=1,
            job_id=1,
            stage="applied",
            created_at=datetime(2026, 11, 30, 0, 0),
        ),
        Application(
            id=2,
            candidate_id=2,
            job_id=1,
            stage="screening",
            created_at=datetime(2026, 12, 1, 0, 0),
        ),
        Application(
            id=3,
            candidate_id=3,
            job_id=1,
            stage="interview",
            created_at=datetime(2026, 12, 2, 0, 0),
        ),
        Application(
            id=4,
            candidate_id=4,
            job_id=1,
            stage="hired",
            created_at=datetime(2026, 12, 3, 0, 0),
        ),
        Application(
            id=5,
            candidate_id=5,
            job_id=2,
            stage="rejected",
            rejection_reason="No fit",
            created_at=datetime(2026, 12, 4, 0, 0),
        ),
        Application(
            id=6,
            candidate_id=6,
            job_id=1,
            stage="offer",
            created_at=datetime(2026, 12, 5, 0, 0),
        ),
    ]
    db.add_all(applications)

    # Stage changes: first transition per application is measured from
    # Application.created_at, later ones from the previous changed_at.
    stage_changes = [
        StageChange(
            id=1, application_id=1, from_stage=None, to_stage="screening",
            changed_at=datetime(2026, 12, 2, 0, 0),
        ),
        StageChange(
            id=2, application_id=2, from_stage=None, to_stage="screening",
            changed_at=datetime(2026, 12, 1, 0, 0),
        ),
        StageChange(
            id=3, application_id=2, from_stage="screening", to_stage="interview",
            changed_at=datetime(2026, 12, 4, 0, 0),
        ),
        StageChange(
            id=4, application_id=3, from_stage=None, to_stage="interview",
            changed_at=datetime(2026, 12, 5, 0, 0),
        ),
        StageChange(
            id=5, application_id=4, from_stage=None, to_stage="offer",
            changed_at=datetime(2026, 12, 6, 0, 0),
        ),
        StageChange(
            id=6, application_id=4, from_stage="offer", to_stage="hired",
            changed_at=datetime(2026, 12, 8, 12, 0),
        ),
        StageChange(
            id=7, application_id=5, from_stage=None, to_stage="rejected",
            changed_at=datetime(2026, 12, 5, 0, 0),
        ),
        StageChange(
            id=8, application_id=6, from_stage=None, to_stage="offer",
            changed_at=datetime(2026, 12, 7, 0, 0),
        ),
    ]
    db.add_all(stage_changes)

    # Interviews: i1 counts; i2 outside the week; i3 inside but cancelled.
    interviews = [
        Interview(
            id=1,
            application_id=3,
            scheduled_at=week_start + timedelta(hours=12),
            status="scheduled",
        ),
        Interview(
            id=2,
            application_id=2,
            scheduled_at=week_start - timedelta(days=1),
            status="scheduled",
        ),
        Interview(
            id=3,
            application_id=3,
            scheduled_at=week_start + timedelta(days=2),
            status="cancelled",
        ),
    ]
    db.add_all(interviews)

    # Scorecards: two submitted on i1, both with mean rating 4.0.
    scorecards = [
        Scorecard(
            id=1,
            interview_id=1,
            interviewer="Alice",
            ratings=[{"category": "technical", "index": 0, "score": 4, "notes": ""}],
            submitted_at=datetime(2026, 12, 6, 0, 0),
        ),
        Scorecard(
            id=2,
            interview_id=1,
            interviewer="Bob",
            ratings=[
                {"category": "technical", "index": 0, "score": 3, "notes": ""},
                {"category": "behavioural", "index": 0, "score": 5, "notes": ""},
            ],
            submitted_at=datetime(2026, 12, 6, 1, 0),
        ),
    ]
    db.add_all(scorecards)
    db.commit()


def test_empty_db_returns_zeros():
    """GET /metrics/overview on an empty DB returns 200 with zeros and nulls."""
    response = client.get("/metrics/overview")
    assert response.status_code == 200
    data = response.json()
    assert data == {
        "open_jobs_count": 0,
        "active_candidates_count": 0,
        "interviews_this_week": 0,
        "offer_acceptance_rate": None,
        "stages": [],
        "avg_days_per_stage": [],
        "average_score_per_job": [],
    }

def _seed_and_override_now() -> None:
    """Seed the fixture through SessionLocal and freeze the endpoint clock."""
    db = SessionLocal()
    _seed_fixture(db, FIXTURE_NOW)
    db.close()
    app.dependency_overrides[metrics_module._now] = lambda: FIXTURE_NOW


def test_overview_matches_fixture_values():
    """Happy path: every field equals the hand-computed fixture answer."""
    _seed_and_override_now()
    data = client.get("/metrics/overview").json()
    assert data == {
        "open_jobs_count": 1,
        "active_candidates_count": 4,
        "interviews_this_week": 1,
        "offer_acceptance_rate": 0.5,
        "stages": [
            {"stage": "applied", "count": 1},
            {"stage": "screening", "count": 1},
            {"stage": "interview", "count": 1},
            {"stage": "offer", "count": 1},
            {"stage": "hired", "count": 1},
            {"stage": "rejected", "count": 1},
        ],
        "avg_days_per_stage": [
            {"stage": "screening", "avg_days": 1.0},
            {"stage": "interview", "avg_days": 3.0},
            {"stage": "offer", "avg_days": 2.5},
            {"stage": "hired", "avg_days": 2.5},
            {"stage": "rejected", "avg_days": 1.0},
        ],
        "average_score_per_job": [
            {"job_id": 1, "job_title": "Senior Engineer", "candidates": 5, "avg_score": 4.0},
            {"job_id": 2, "job_title": "Data Analyst", "candidates": 1, "avg_score": None},
        ],
    }


def test_job_id_int_filter():
    """job_id=1 scopes stages, acceptance and the score row to job A only."""
    _seed_and_override_now()
    data = client.get("/metrics/overview", params={"job_id": "1"}).json()
    assert sum(s["count"] for s in data["stages"]) == 5
    assert data["offer_acceptance_rate"] == 0.5
    assert data["average_score_per_job"] == [
        {"job_id": 1, "job_title": "Senior Engineer", "candidates": 5, "avg_score": 4.0},
    ]


def test_job_id_accepts_title_string():
    """The #115 UI sends job titles: job_id='Senior Engineer' equals job_id=1."""
    _seed_and_override_now()
    data_title = client.get("/metrics/overview", params={"job_id": "Senior Engineer"}).json()
    data_id = client.get("/metrics/overview", params={"job_id": "1"}).json()
    assert data_title == data_id


def test_unknown_job_returns_404():
    """Unknown int id and unknown title both 404 with structured detail."""
    _seed_and_override_now()
    response = client.get("/metrics/overview", params={"job_id": "999"})
    assert response.status_code == 404
    assert response.json()["detail"] == "Job not found."
    response = client.get("/metrics/overview", params={"job_id": "Nonsense Role"})
    assert response.status_code == 404
    assert response.json()["detail"] == "Job not found."


def test_from_to_filter_bounds_avg_days():
    """Only stage transitions with changed_at inside [from 00:00, to 24:00) count."""
    _seed_and_override_now()
    data = client.get(
        "/metrics/overview", params={"from": "2026-12-05", "to": "2026-12-08"}
    ).json()
    assert data["avg_days_per_stage"] == [
        {"stage": "interview", "avg_days": 3.0},
        {"stage": "offer", "avg_days": 2.5},
        {"stage": "hired", "avg_days": 2.5},
        {"stage": "rejected", "avg_days": 1.0},
    ]


def test_from_only_filter():
    """from without to is a valid half-open window."""
    _seed_and_override_now()
    data = client.get("/metrics/overview", params={"from": "2026-12-07"}).json()
    assert data["avg_days_per_stage"] == [
        {"stage": "offer", "avg_days": 2.0},
        {"stage": "hired", "avg_days": 2.5},
    ]


def test_invalid_date_returns_422():
    """from=not-a-date is FastAPI's standard validation error."""
    response = client.get("/metrics/overview", params={"from": "not-a-date"})
    assert response.status_code == 422


def test_numeric_title_is_matched_by_title_not_id():
    """Regression for incident #124: an all-digit title like "2026" must be
    resolved by exact-title match, not as an integer id."""
    db = SessionLocal()
    # Job titled "2026" with an id that is NOT 2026.
    job = JobOpening(id=7, title="2026", status="open")
    db.add(job)
    # Decoy: a different job that does own id 2026; it must not shadow the title.
    db.add(JobOpening(id=2026, title="Unrelated", status="open"))
    db.add(
        Candidate(id=1, full_name="Candidate One")
    )
    db.add(
        Application(
            id=1, candidate_id=1, job_id=7, stage="applied",
            created_at=datetime(2026, 12, 8, 0, 0),
        )
    )
    db.commit()
    db.close()
    app.dependency_overrides[metrics_module._now] = lambda: FIXTURE_NOW

    response = client.get("/metrics/overview", params={"job_id": "2026"})
    assert response.status_code == 200
    data = response.json()
    # Metrics must be scoped to the job titled "2026" (id 7), not id 2026.
    assert data["active_candidates_count"] == 1
    assert data["stages"] == [{"stage": "applied", "count": 1}]


def test_numeric_id_without_all_digit_title_falls_back_to_id():
    """A numeric id whose job has no all-digit title still resolves via id."""
    db = SessionLocal()
    db.add(JobOpening(id=2026, title="Unrelated", status="open"))
    db.commit()
    db.close()
    app.dependency_overrides[metrics_module._now] = lambda: FIXTURE_NOW

    response = client.get("/metrics/overview", params={"job_id": "2026"})
    assert response.status_code == 200


