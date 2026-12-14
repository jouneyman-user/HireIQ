"""Tests for the /resumes endpoints."""
import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.routers.resumes as resumes_module
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models.resume import Resume

client = TestClient(app)
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def reset_db(tmp_path, monkeypatch):
    """Run against a fresh DB schema; redirect uploads to a temp directory."""
    monkeypatch.setattr(resumes_module, "UPLOAD_DIR", str(tmp_path))
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def _pdf_file():
    return ("file", ("test.pdf", io.BytesIO(b"%PDF-1.4 fake content"), "application/pdf"))


def _docx_file():
    return (
        "file",
        (
            "test.docx",
            io.BytesIO(b"PK fake docx content"),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ),
    )


def _txt_file():
    return ("file", ("resume.txt", io.BytesIO(b"Jane Doe\nPython Engineer"), "text/plain"))


def test_upload_returns_201():
    """POST /resumes/ with a valid PDF should return HTTP 201."""
    response = client.post(
        "/resumes/",
        data={"candidate_name": "Alice", "candidate_email": "alice@test.com"},
        files=[_pdf_file()],
    )
    assert response.status_code == 201


def test_upload_returns_resume_metadata():
    """POST /resumes/ response body should include all resume metadata fields."""
    response = client.post(
        "/resumes/",
        data={"candidate_name": "Alice", "candidate_email": "alice@test.com"},
        files=[_pdf_file()],
    )
    data = response.json()
    assert data["candidate_name"] == "Alice"
    assert data["candidate_email"] == "alice@test.com"
    assert data["content_type"] == "application/pdf"
    assert data["original_filename"] == "test.pdf"
    assert "id" in data
    assert "stored_filename" in data
    assert "file_size_bytes" in data
    assert "uploaded_at" in data


def test_upload_rejects_invalid_type():
    """POST /resumes/ with a non-PDF/DOCX/TXT file should return HTTP 415."""
    bad_file = ("file", ("test.png", io.BytesIO(b"\x89PNG fake"), "image/png"))
    response = client.post(
        "/resumes/",
        data={"candidate_name": "Bob", "candidate_email": "bob@test.com"},
        files=[bad_file],
    )
    assert response.status_code == 415


def test_upload_txt_stores_extracted_text():
    """POST /resumes/ with a .txt file should persist its contents as extracted text."""
    txt = io.BytesIO("Jane Doe\nPython Engineer".encode("latin-1"))
    response = client.post(
        "/resumes/",
        data={"candidate_name": "Dan", "candidate_email": "dan@test.com"},
        files=[("file", ("resume.txt", txt, "text/plain"))],
    )
    assert response.status_code == 201
    data = response.json()
    assert "extracted_text" not in data
    assert data["text_length"] == len("Jane Doe\nPython Engineer")
    # Text is actually persisted in the database
    stored = client.get(f"/resumes/{data['id']}")
    assert stored.status_code == 200
    with SessionLocal() as db:
        resume = db.query(Resume).filter(Resume.id == data["id"]).first()
        assert resume.extracted_text == "Jane Doe\nPython Engineer"


def test_upload_scanned_pdf_returns_201_with_extraction_warning():
    """A valid but text-less PDF should still upload with an extraction_warning."""
    empty_pdf = (FIXTURES / "resume_empty.pdf").read_bytes()
    response = client.post(
        "/resumes/",
        data={"candidate_name": "Eve", "candidate_email": "eve@test.com"},
        files=[("file", ("scan.pdf", io.BytesIO(empty_pdf), "application/pdf"))],
    )
    assert response.status_code == 201
    data = response.json()
    assert "extraction_warning" in data
    assert data["text_length"] == 0
    with SessionLocal() as db:
        resume = db.query(Resume).filter(Resume.id == data["id"]).first()
        assert resume.extracted_text is None


def test_upload_corrupt_pdf_returns_201_with_extraction_warning():
    """Corrupt bytes claiming to be a PDF should not crash the endpoint."""
    response = client.post(
        "/resumes/",
        data={"candidate_name": "Frank", "candidate_email": "frank@test.com"},
        files=[_pdf_file()],
    )
    assert response.status_code == 201
    data = response.json()
    assert "extraction_warning" in data
    assert data["text_length"] == 0


def test_list_responses_include_text_length_and_no_extracted_text():
    """GET /resumes/ should expose text_length, never the full extracted text."""
    client.post(
        "/resumes/",
        data={"candidate_name": "Gina", "candidate_email": "gina@test.com"},
        files=[_txt_file()],
    )
    response = client.get("/resumes/")
    assert response.status_code == 200
    entry = next(r for r in response.json() if r["candidate_name"] == "Gina")
    assert "extracted_text" not in entry
    assert entry["text_length"] > 0


def test_upload_rejects_large_file():
    """POST /resumes/ with a file exceeding 10 MB should return HTTP 413."""
    large_content = b"x" * (10 * 1024 * 1024 + 1)
    large_file = ("file", ("big.pdf", io.BytesIO(large_content), "application/pdf"))
    response = client.post(
        "/resumes/",
        data={"candidate_name": "Carol", "candidate_email": "carol@test.com"},
        files=[large_file],
    )
    assert response.status_code == 413


def test_list_resumes():
    """GET /resumes/ should return all uploaded resumes."""
    client.post(
        "/resumes/",
        data={"candidate_name": "Alice", "candidate_email": "alice@test.com"},
        files=[_pdf_file()],
    )
    response = client.get("/resumes/")
    assert response.status_code == 200
    assert len(response.json()) >= 1


def test_list_resumes_ordered():
    """GET /resumes/ should return resumes with newest upload first."""
    client.post(
        "/resumes/",
        data={"candidate_name": "Alice", "candidate_email": "alice@test.com"},
        files=[_pdf_file()],
    )
    client.post(
        "/resumes/",
        data={"candidate_name": "Bob", "candidate_email": "bob@test.com"},
        files=[_docx_file()],
    )
    response = client.get("/resumes/")
    data = response.json()
    assert response.status_code == 200
    assert len(data) == 2
    # Newest first — Bob was uploaded second
    assert data[0]["candidate_name"] == "Bob"
    assert data[1]["candidate_name"] == "Alice"


def test_get_resume_by_id():
    """GET /resumes/{id} should return the resume with the matching ID."""
    upload = client.post(
        "/resumes/",
        data={"candidate_name": "Alice", "candidate_email": "alice@test.com"},
        files=[_pdf_file()],
    )
    resume_id = upload.json()["id"]
    response = client.get(f"/resumes/{resume_id}")
    assert response.status_code == 200
    assert response.json()["id"] == resume_id


def test_get_resume_404():
    """GET /resumes/{id} with a non-existent ID should return HTTP 404."""
    response = client.get("/resumes/99999")
    assert response.status_code == 404


# --- #145: optional limit query parameter on GET /resumes/ ---


def test_list_without_limit_returns_all():
    """GET /resumes/ without limit should return every uploaded resume."""
    for name in ("Alice", "Bob", "Carol"):
        client.post(
            "/resumes/",
            data={"candidate_name": name, "candidate_email": f"{name.lower()}@test.com"},
            files=[_txt_file()],
        )
    response = client.get("/resumes/")
    assert response.status_code == 200
    assert len(response.json()) == 3


def test_list_with_valid_limit_returns_newest_first():
    """GET /resumes/?limit=2 should return only the 2 newest resumes."""
    for name in ("Alice", "Bob", "Carol"):
        client.post(
            "/resumes/",
            data={"candidate_name": name, "candidate_email": f"{name.lower()}@test.com"},
            files=[_txt_file()],
        )
    response = client.get("/resumes/?limit=2")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    # Newest first — Carol was uploaded last
    assert data[0]["candidate_name"] == "Carol"
    assert data[1]["candidate_name"] == "Bob"


def test_list_limit_larger_than_count_returns_all():
    """A limit above the number of resumes should return all resumes."""
    for name in ("Alice", "Bob"):
        client.post(
            "/resumes/",
            data={"candidate_name": name, "candidate_email": f"{name.lower()}@test.com"},
            files=[_txt_file()],
        )
    response = client.get("/resumes/?limit=10")
    assert response.status_code == 200
    assert len(response.json()) == 2


@pytest.mark.parametrize("bad_limit", ["0", "-1", "101", "abc"])
def test_list_invalid_limit_returns_422(bad_limit):
    """GET /resumes/ with an out-of-range or non-numeric limit should 422."""
    response = client.get(f"/resumes/?limit={bad_limit}")
    assert response.status_code == 422
