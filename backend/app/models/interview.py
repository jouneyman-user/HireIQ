from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String

from app.database import Base


class Interview(Base):
    """An interview scheduled for an application, per ticket #107."""

    __tablename__ = "interviews"

    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=False, index=True)
    # Plain column, no FK: the sessions table (#71) does not exist yet.
    session_id = Column(Integer, nullable=True)
    scheduled_at = Column(DateTime, nullable=False, index=True)
    duration_minutes = Column(Integer, nullable=True)
    interviewers = Column(JSON, nullable=True)
    format = Column(String(50), nullable=True)
    location_or_link = Column(String(512), nullable=True)
    status = Column(String(50), nullable=False, default="scheduled")