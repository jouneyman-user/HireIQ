"""Unit tests for the resume parser service (app.services.resume_parser)."""
from pathlib import Path

import pytest

from app.services.resume_parser import ResumeParseError, extract_text

FIXTURES = Path(__file__).parent / "fixtures"


def test_extract_text_from_text_pdf_returns_page_text():
    contents = (FIXTURES / "resume_text.pdf").read_bytes()
    text = extract_text(contents, "application/pdf")
    assert "Jane Doe" in text
    assert "Backend Engineer" in text


def test_extract_text_joins_multiple_pages_with_newline():
    contents = (FIXTURES / "resume_multipage.pdf").read_bytes()
    text = extract_text(contents, "application/pdf")
    assert "Page One" in text
    assert "Page Two" in text
    assert "\n" in text


def test_extract_text_from_scanned_empty_pdf_returns_empty_string():
    contents = (FIXTURES / "resume_empty.pdf").read_bytes()
    assert extract_text(contents, "application/pdf") == ""


def test_extract_text_from_corrupt_pdf_bytes_raises_parse_error():
    with pytest.raises(ResumeParseError):
        extract_text(b"%PDF-1.4 fake content", "application/pdf")


def test_extract_text_from_utf8_txt_returns_content():
    contents = (FIXTURES / "resume_utf8.txt").read_bytes()
    assert "café" in extract_text(contents, "text/plain")


def test_extract_text_from_latin1_txt_falls_back_to_latin1():
    contents = (FIXTURES / "resume_latin1.txt").read_bytes()
    assert "José" in extract_text(contents, "text/plain")


def test_extract_text_from_unsupported_content_type_raises_parse_error():
    with pytest.raises(ResumeParseError):
        extract_text(b"PK\x03\x04 fake docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")


def test_extract_text_from_empty_bytes_raises_parse_error():
    with pytest.raises(ResumeParseError):
        extract_text(b"", "text/plain")