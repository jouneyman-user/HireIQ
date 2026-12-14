"""Reproduction for issue #133: a TXT resume with only blank lines is saved
as if it had text.

POST /resumes/ with a `text/plain` file containing only spaces and blank
lines should be treated as having no text: `text_length` should be 0 and the
response should carry an `extraction_warning`, like it does for a scanned
PDF. Instead, the API returns 201 with `text_length: 7` and no warning.
"""
import io

import pytest
from fastapi.testclient import TestClient

import app.routers.resumes as resumes_module
from app.database import Base, engine
from app.main import app

client = TestClient(app)

WHITESPACE_ONLY = b"   \n\n  "


@pytest.fixture(autouse=True)
def reset_db(tmp_path, monkeypatch):
    """Run against a fresh DB schema; redirect uploads to a temp directory."""
    monkeypatch.setattr(resumes_module, "UPLOAD_DIR", str(tmp_path))
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def _whitespace_txt_file():
    return ("file", ("blank.txt", io.BytesIO(WHITESPACE_ONLY), "text/plain"))


def test_issue_133_whitespace_only_txt_has_text_length_zero():
    """Whitespace-only text counts as no text: text_length should be 0."""
    response = client.post(
        "/resumes/",
        data={"candidate_name": "Alice", "candidate_email": "alice@test.com"},
        files=[_whitespace_txt_file()],
    )
    assert response.status_code == 201
    data = response.json()
    assert data["text_length"] == 0, (
        f"Expected text_length 0 for a whitespace-only TXT file, "
        f"got {data['text_length']}"
    )


def test_issue_133_whitespace_only_txt_carries_extraction_warning():
    """A whitespace-only TXT upload should carry an extraction_warning."""
    response = client.post(
        "/resumes/",
        data={"candidate_name": "Alice", "candidate_email": "alice@test.com"},
        files=[_whitespace_txt_file()],
    )
    assert response.status_code == 201
    data = response.json()
    assert "extraction_warning" in data, (
        "Expected an extraction_warning for a whitespace-only TXT file, "
        "but the response carries none"
    )


def test_issue_133_tabs_and_crlf_only_txt_has_text_length_zero():
    """Tabs and CRLF-only content also count as no text."""
    response = client.post(
        "/resumes/",
        data={"candidate_name": "Alice", "candidate_email": "alice@test.com"},
        files=[("file", ("blank.txt", io.BytesIO(b"\t\r\n \t\r\n"), "text/plain"))],
    )
    assert response.status_code == 201
    assert response.json()["text_length"] == 0


def test_issue_133_whitespace_only_txt_stores_none_extracted_text():
    """The stored row keeps extracted_text=None, like the scanned-PDF path."""
    response = client.post(
        "/resumes/",
        data={"candidate_name": "Alice", "candidate_email": "alice@test.com"},
        files=[_whitespace_txt_file()],
    )
    assert response.status_code == 201
    from app.database import SessionLocal
    from app.models.resume import Resume

    db = SessionLocal()
    try:
        resume = db.query(Resume).filter_by(candidate_email="alice@test.com").one()
        assert resume.extracted_text is None
    finally:
        db.close()