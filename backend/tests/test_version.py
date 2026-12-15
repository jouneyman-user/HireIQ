"""Tests for the /version endpoint."""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_version_returns_200():
    """GET /version should return HTTP 200."""
    response = client.get("/version")
    assert response.status_code == 200


def test_version_returns_name_and_version_fields():
    """GET /version should return JSON containing 'name' and 'version'."""
    response = client.get("/version")
    data = response.json()
    assert "name" in data
    assert "version" in data


def test_version_name_matches_app_title():
    """The 'name' field should equal the FastAPI app's title."""
    response = client.get("/version")
    data = response.json()
    assert data["name"] == app.title


def test_version_version_matches_app_version():
    """The 'version' field should equal the FastAPI app's version."""
    response = client.get("/version")
    data = response.json()
    assert data["version"] == app.version