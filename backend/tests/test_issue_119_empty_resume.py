"""Reproduction for issue #119: uploading an empty resume file succeeds.

POST /resumes/ with a 0-byte `application/pdf` file should be rejected with a
4xx error (e.g. 400/422, "The file is empty") and nothing should be saved.
Instead, the API returns 201 Created and stores a resume record with
`file_size_bytes: 0` plus an empty file in the upload folder.
"""
import io

import pytest
from fastapi.testclient import TestClient

import app.routers.resumes as resumes_module
from app.database import Base, engine
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_db(tmp_path, monkeypatch):
    """Run against a fresh DB schema; redirect uploads to a temp directory."""
    monkeypatch.setattr(resumes_module, "UPLOAD_DIR", str(tmp_path))
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def _empty_pdf_file():
    return ("file", ("empty.pdf", io.BytesIO(b""), "application/pdf"))


def test_issue_119_upload_empty_file_rejected_with_4xx():
    """POST /resumes/ with a 0-byte PDF should be rejected with a 4xx error."""
    response = client.post(
        "/resumes/",
        data={"candidate_name": "Alice", "candidate_email": "alice@test.com"},
        files=[_empty_pdf_file()],
    )
    assert 400 <= response.status_code < 500, (
        f"Expected 4xx rejection of an empty file, got {response.status_code}"
    )


def test_issue_119_upload_empty_file_not_saved():
    """A rejected empty upload must not create a resume record."""
    client.post(
        "/resumes/",
        data={"candidate_name": "Alice", "candidate_email": "alice@test.com"},
        files=[_empty_pdf_file()],
    )
    response = client.get("/resumes/")
    assert response.status_code == 200
    assert response.json() == [], (
        "Empty file was saved as a resume record; expected nothing to be stored"
    )