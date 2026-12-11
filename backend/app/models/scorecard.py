from datetime import datetime

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String, Text

from app.database import Base


class Scorecard(Base):
    """Interview feedback for an interview, per ticket #109."""

    __tablename__ = "scorecards"

    id = Column(Integer, primary_key=True, index=True)
    interview_id = Column(Integer, ForeignKey("interviews.id"), nullable=False, index=True)
    interviewer = Column(String(255), nullable=False)
    ratings = Column(JSON, nullable=True)
    overall_recommendation = Column(String(50), nullable=True)
    summary_notes = Column(Text, nullable=True)
    submitted_at = Column(DateTime, nullable=True)  # null = still a draft
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)