"""Reproduction for issue #140: GET /metrics/overview silently returns
nothing when ``from`` is after ``to``.

A request with ``?from=2026-12-10&to=2026-12-01`` currently returns 200 with
an empty ``avg_days_per_stage`` list, with no hint that the dates are
backwards. Expected: 422 with a clear message ("from must be on or before
to") when ``from`` is later than ``to``.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session  # noqa: F401

from app.database import Base, engine
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_db():
    """Fresh DB schema per test (same pattern as test_metrics.py)."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def test_issue_140_from_after_to_returns_422():
    response = client.get("/metrics/overview", params={"from": "2026-12-10", "to": "2026-12-01"})

    assert response.status_code == 422, (
        f"expected 422 for a reversed date range, got {response.status_code} "
        f"with body {response.text}"
    )
    assert "from must be on or before to" in response.text


def test_issue_140_reversed_range_with_unknown_job_still_422():
    """Validation runs before job resolution: 422 wins over 404."""
    response = client.get(
        "/metrics/overview",
        params={"from": "2026-12-10", "to": "2026-12-01", "job_id": "No Such Job"},
    )
    assert response.status_code == 422
    assert "from must be on or before to" in response.text


def test_issue_140_equal_dates_are_valid():
    """``from == to`` is a valid single-day range (the message permits equality)."""
    response = client.get("/metrics/overview", params={"from": "2026-12-05", "to": "2026-12-05"})
    assert response.status_code == 200


def test_issue_140_half_open_windows_stay_valid():
    """Missing from or to keeps the current half-open behaviour (200)."""
    from_only = client.get("/metrics/overview", params={"from": "2026-12-07"})
    assert from_only.status_code == 200
    to_only = client.get("/metrics/overview", params={"to": "2026-12-07"})
    assert to_only.status_code == 200