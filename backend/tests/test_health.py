"""Tests for the /health endpoint."""
import time

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_200():
    """GET /health should return HTTP 200."""
    response = client.get("/health")
    assert response.status_code == 200


def test_health_returns_ok_status():
    """GET /health should return {"status": "ok", ...}."""
    response = client.get("/health")
    data = response.json()
    assert data["status"] == "ok"


def test_health_returns_iso8601_timestamp():
    """GET /health should include an ISO-8601 UTC timestamp."""
    response = client.get("/health")
    data = response.json()
    assert "timestamp" in data
    # ISO-8601 timestamps end with +00:00 for UTC
    assert "+00:00" in data["timestamp"] or data["timestamp"].endswith("Z")


def test_health_returns_uptime_seconds_as_non_negative_int():
    """/health should include uptime_seconds: a non-negative integer."""
    response = client.get("/health")
    data = response.json()
    assert isinstance(data["uptime_seconds"], int)
    assert not isinstance(data["uptime_seconds"], bool)
    assert data["uptime_seconds"] >= 0


def test_health_uptime_seconds_never_decreases():
    """Two /health calls a moment apart should never give a smaller uptime."""
    first = client.get("/health").json()["uptime_seconds"]
    time.sleep(0.05)
    second = client.get("/health").json()["uptime_seconds"]
    assert second >= first
