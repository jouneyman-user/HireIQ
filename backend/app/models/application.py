from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, UniqueConstraint

from app.database import Base

STAGES: list[str] = ["applied", "screening", "interview", "offer", "hired", "rejected"]
ACTIVE_STAGES: list[str] = ["applied", "screening", "interview", "offer"]


class Application(Base):
    """A candidate's application to one job, per ticket #95."""

    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("candidate_id", "job_id", name="uq_candidate_job"),)

    id = Column(Integer, primary_key=True, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False, index=True)
    job_id = Column(Integer, ForeignKey("job_openings.id"), nullable=False, index=True)
    stage = Column(String(50), nullable=False, default="applied", index=True)
    rejection_reason = Column(String(512), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)