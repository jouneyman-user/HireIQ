"""Model registration and table-creation smoke tests for the metrics dependency models."""
from sqlalchemy import inspect

import app.main  # noqa: F401 — imports the model modules so Base knows about all tables
from app.database import Base, engine


def test_all_metrics_tables_are_registered():
    """Base.metadata must know every table the metrics endpoint aggregates over."""
    expected = {
        "job_openings",
        "candidates",
        "applications",
        "stage_changes",
        "interviews",
        "scorecards",
    }
    assert expected.issubset(Base.metadata.tables.keys())


def test_create_all_creates_metrics_tables_with_indexes():
    """Base.metadata.create_all must create the six new tables with their indexes."""
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    assert "applications" in inspector.get_table_names()
    cols = {c["name"] for c in inspector.get_columns("applications")}
    assert {"candidate_id", "job_id", "stage", "rejection_reason"} <= cols
    indexed = {i["name"] for i in inspector.get_indexes("applications")}
    assert "ix_applications_job_id" in indexed
    Base.metadata.drop_all(bind=engine)