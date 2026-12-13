"""Extract plain text from uploaded resume files.

Turns raw file bytes into text for PDF (`pdfplumber`) and plain-text
(`text/plain`) uploads. Used by the resume upload endpoint (#40) so
question generation can work from the candidate's actual experience.
"""
import io

import pdfplumber

PDF_CONTENT_TYPE = "application/pdf"
TEXT_CONTENT_TYPE = "text/plain"


class ResumeParseError(Exception):
    """Raised when file bytes cannot be turned into text."""


def extract_text(contents: bytes, content_type: str) -> str:
    """Return the plain text of a resume file.

    PDF → page texts joined with "\\n" (empty string for text-less/scanned PDFs).
    text/plain → decoded as UTF-8 with a latin-1 fallback.

    Raises ResumeParseError on empty bytes, unreadable/corrupt PDFs and
    unsupported content types.
    """
    if not contents:
        raise ResumeParseError("Empty file: no bytes to extract.")

    if content_type == PDF_CONTENT_TYPE:
        return _extract_pdf_text(contents)
    if content_type == TEXT_CONTENT_TYPE:
        return _decode_text(contents)
    raise ResumeParseError(f"Unsupported content type for text extraction: {content_type}.")


def _extract_pdf_text(contents: bytes) -> str:
    try:
        with pdfplumber.open(io.BytesIO(contents)) as pdf:
            pages = [page.extract_text() or "" for page in pdf.pages]
    except ResumeParseError:
        raise
    except Exception as exc:  # pdfplumber/pdfminer raise many exception types
        raise ResumeParseError(f"Could not read PDF: {exc}") from exc
    return "\n".join(pages)


def _decode_text(contents: bytes) -> str:
    try:
        return contents.decode("utf-8")
    except UnicodeDecodeError:
        return contents.decode("latin-1")