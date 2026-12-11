from datetime import datetime

from sqlalchemy import JSON, Column, DateTime, Integer, String, Text

from app.database import Base


class JobOpening(Base):
    """Job opening per ticket #54; the funnel's top-level unit."""

    __tablename__ = "job_openings"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False, index=True)
    department = Column(String(255), nullable=True)
    location = Column(String(255), nullable=True)
    employment_type = Column(String(255), nullable=True)
    seniority_level = Column(String(255), nullable=True)
    key_skills = Column(JSON, nullable=True)
    description = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default="draft", index=True)
    openings_count = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)