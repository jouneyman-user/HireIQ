"""Reproduction for issue #135: POST /generate accepts key_skills that are
only blank strings.

A payload with `key_skills: ["", "   "]` is accepted and the request goes
on to the AI call, as if skills had been given. Expected: 422 with a clear
message, the same as when `key_skills` is an empty list — blank or
whitespace-only entries should not count as skills.
"""
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

_SAMPLE_QUESTIONS = {
    "technical": [
        {"text": "Q-T1", "follow_up": "FU-T1", "what_to_listen_for": "W-T1"},
    ],
    "behavioural": [
        {"text": "Q-B1", "follow_up": "FU-B1", "what_to_listen_for": "W-B1"},
    ],
    "culture_fit": [
        {"text": "Q-C1", "follow_up": "FU-C1", "what_to_listen_for": "W-C1"},
    ],
}


def _valid_payload() -> dict:
    return {
        "resume_text": "Alice has 5 years of Python backend experience building REST APIs.",
        "job_title": "Backend Engineer",
        "seniority_level": "Senior",
        "key_skills": ["Python", "FastAPI", "PostgreSQL"],
    }


@patch("app.routers.generate.generate_interview_questions", return_value=_SAMPLE_QUESTIONS)
def test_issue_135_blank_only_key_skills_returns_422(mock_gen):
    """key_skills with only blank/whitespace entries must return 422, not go to the AI call."""
    payload = _valid_payload()
    payload["key_skills"] = ["", "   "]
    response = client.post("/generate/", json=payload)
    mock_gen.assert_not_called()
    assert response.status_code == 422, (
        f"Expected 422 for blank-only key_skills, got {response.status_code}"
    )

@patch("app.routers.generate.generate_interview_questions", return_value=_SAMPLE_QUESTIONS)
def test_issue_135_single_blank_key_skill_returns_422(mock_gen):
    """A single whitespace-only entry must also be rejected."""
    payload = _valid_payload()
    payload["key_skills"] = ["  "]
    response = client.post("/generate/", json=payload)
    mock_gen.assert_not_called()
    assert response.status_code == 422


@patch("app.routers.generate.generate_interview_questions", return_value=_SAMPLE_QUESTIONS)
def test_issue_135_mixed_blank_and_valid_skills_passes_trimmed(mock_gen):
    """Blank entries are dropped; remaining skills are trimmed before the AI call."""
    payload = _valid_payload()
    payload["key_skills"] = [" Python ", "   ", "FastAPI"]
    response = client.post("/generate/", json=payload)
    assert response.status_code == 200
    mock_gen.assert_called_once()
    assert mock_gen.call_args.kwargs["key_skills"] == ["Python", "FastAPI"]
