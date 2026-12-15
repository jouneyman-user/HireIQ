"""Tests for the X-Request-ID middleware."""
import uuid

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_response_has_uuid4_request_id():
    """GET /health should return an X-Request-ID header that parses as UUID4."""
    response = client.get("/health")
    request_id = response.headers["X-Request-ID"]
    parsed = uuid.UUID(request_id)
    assert parsed.version == 4


def test_valid_incoming_request_id_is_echoed():
    """A valid client-supplied X-Request-ID should be reused on the response."""
    response = client.get("/health", headers={"X-Request-ID": "abc-123"})
    assert response.headers["X-Request-ID"] == "abc-123"


def test_invalid_incoming_request_id_yields_fresh_uuid():
    """An invalid X-Request-ID should be ignored and replaced with a new UUID."""
    response = client.get("/health", headers={"X-Request-ID": "bad id!"})
    request_id = response.headers["X-Request-ID"]
    assert request_id != "bad id!"
    parsed = uuid.UUID(request_id)
    assert parsed.version == 4