"""Tests for the GET /metrics/overview endpoint."""
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import Base, engine
from app.main import app
from app.models.application import Application
from app.models.candidate import Candidate
from app.models.interview import Interview
from app.models.job_opening import JobOpening
from app.models.scorecard import Scorecard
from app.models.stage_change import StageChange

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
            created_at=datetime(2026, 12, 1, 0, 0),
        ),
        Application(
            id=2,
            candidate_id=2,
            job_id=1,
            stage="screening",
            created_at=datetime(2026, 11, 30, 0, 0),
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