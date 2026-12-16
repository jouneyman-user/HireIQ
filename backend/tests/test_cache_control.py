"""Tests for the Cache-Control: no-store middleware."""
from fastapi import Response
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_response_has_no_store_cache_control():
    """GET /health should return Cache-Control: no-store."""
    response = client.get("/health")
    assert response.headers["Cache-Control"] == "no-store"


def test_route_setting_own_cache_control_keeps_it():
    """A route that sets its own Cache-Control should not be overwritten."""

    @app.get("/_test_cache_control")
    def _set_cache_control():
        return Response(content=b"{}", media_type="application/json", headers={"Cache-Control": "public, max-age=60"})

    try:
        response = client.get("/_test_cache_control")
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == "public, max-age=60"
    finally:
        app.router.routes = [r for r in app.router.routes if getattr(r, "path", None) != "/_test_cache_control"]