"""Tests for the idempotent database migration (migrations.init_db)."""
from sqlalchemy import create_engine, inspect, text

from app.models.resume import Resume
from migrations.init_db import add_missing_columns

# The resumes table exactly as it existed before issue #40 (no extracted_text).
_LEGACY_RESUMES_DDL = """
CREATE TABLE resumes (
    id INTEGER NOT NULL,
    candidate_name VARCHAR(255) NOT NULL,
    candidate_email VARCHAR(255) NOT NULL,
    original_filename VARCHAR(512) NOT NULL,
    stored_filename VARCHAR(512) NOT NULL UNIQUE,
    content_type VARCHAR(100) NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    uploaded_at DATETIME NOT NULL,
    PRIMARY KEY (id)
)
"""


def _legacy_engine(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    with engine.connect() as conn:
        conn.execute(text(_LEGACY_RESUMES_DDL))
        conn.execute(
            text(
                "INSERT INTO resumes (candidate_name, candidate_email, original_filename,"
                " stored_filename, content_type, file_size_bytes, uploaded_at)"
                " VALUES ('Alice', 'alice@test.com', 'a.pdf', 'a.pdf',"
                " 'application/pdf', 123, '2026-12-11 00:00:00')"
            )
        )
        conn.commit()
    return engine


def test_add_missing_columns_adds_extracted_text_and_keeps_rows(tmp_path):
    engine = _legacy_engine(tmp_path)
    added = add_missing_columns(engine)
    assert added == ["extracted_text"]
    columns = {col["name"] for col in inspect(engine).get_columns("resumes")}
    assert "extracted_text" in columns
    with engine.connect() as conn:
        row = conn.execute(text("SELECT candidate_name FROM resumes")).fetchone()
    assert row[0] == "Alice"


def test_add_missing_columns_is_idempotent(tmp_path):
    engine = _legacy_engine(tmp_path)
    add_missing_columns(engine)
    assert add_missing_columns(engine) == []


def test_add_missing_columns_on_fresh_schema_adds_nothing(tmp_path):
    # Simulate a schema created before #40 (table without extracted_text)
    engine = _legacy_engine(tmp_path)
    assert add_missing_columns(engine) == ["extracted_text"]
    # A DB already migrated (or freshly created via create_all) gets nothing
    engine2 = create_engine(f"sqlite:///{tmp_path / 'fresh.db'}")
    Resume.__table__.create(bind=engine2)
    assert add_missing_columns(engine2) == []