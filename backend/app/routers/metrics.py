"""Read-only hiring metrics for the dashboard (epic #64, issue #114).

All values are computed with SQLAlchemy ORM ``func`` expressions (no raw SQL —
SECURITY.md). Timestamps are stored naive-UTC per the repo convention (#43
tracks the tz debt), so tz-aware window edges are stripped to naive UTC once,
in :func:`_week_window` and the from/to expansion.
"""
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.application import ACTIVE_STAGES, STAGES, Application
from app.models.interview import Interview
from app.models.job_opening import JobOpening
from app.models.scorecard import Scorecard
from app.models.stage_change import StageChange

router = APIRouter(prefix="/metrics", tags=["metrics"])

_EXCLUDED_INTERVIEW_STATUSES = ("cancelled",)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _now() -> datetime:
    """Current instant; tests override this dependency via app.dependency_overrides."""
    return datetime.now(UTC)


def _week_window(now: datetime) -> tuple[datetime, datetime]:
    """(Monday 00:00 of ``now``'s week, following Monday 00:00 exclusive), naive UTC."""
    monday = (now - timedelta(days=now.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    return monday, monday + timedelta(days=7)


def _resolve_job(db: Session, job_id: str) -> JobOpening:
    """Resolve a job by exact title or integer id; 404 when unknown.

    Exact-title match is tried first (and for every input, not just
    non-numeric ones) so an all-digit title such as "2026" is not
    misinterpreted as an integer id — the dashboard filter only ever
    sends titles (incident #124).
    """
    job = db.query(JobOpening).filter(JobOpening.title == job_id).first()
    if job is None and job_id.isdigit():
        job = db.query(JobOpening).filter(JobOpening.id == int(job_id)).first()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


def _open_jobs_count(db: Session) -> int:
    return db.query(func.count(JobOpening.id)).filter(JobOpening.status == "open").scalar() or 0


def _active_candidates(db: Session, job_id: int | None) -> int:
    query = (
        db.query(func.count(func.distinct(Application.candidate_id)))
        .filter(Application.stage.in_(ACTIVE_STAGES))
    )
    if job_id is not None:
        query = query.filter(Application.job_id == job_id)
    return query.scalar() or 0


def _stage_counts(db: Session, job_id: int | None) -> list[dict]:
    query = db.query(Application.stage, func.count(Application.id)).group_by(
        Application.stage
    )
    if job_id is not None:
        query = query.filter(Application.job_id == job_id)
    counts = dict(query.all())
    return [{"stage": stage, "count": counts[stage]} for stage in STAGES if stage in counts]


def _interviews_this_week(db: Session, job_id: int | None, now: datetime) -> int:
    week_start, week_end = _week_window(now)
    query = (
        db.query(func.count(Interview.id))
        .filter(
            Interview.scheduled_at >= week_start,
            Interview.scheduled_at < week_end,
            Interview.status.notin_(_EXCLUDED_INTERVIEW_STATUSES),
        )
        .join(Application, Interview.application_id == Application.id)
    )
    if job_id is not None:
        query = query.filter(Application.job_id == job_id)
    return query.scalar() or 0


def _avg_days_per_stage(
    db: Session, job_id: int | None, date_from: date | None, date_to: date | None
) -> list[dict]:
    """Average days per destination stage from stage_changes.

    For each transition, days = changed_at minus the previous transition of the
    same application (or Application.created_at for the first). The baseline
    timestamp is never dropped by the from/to window: transitions are diffed
    unfiltered per application, then only the transitions inside the window
    contribute to the averages.
    """
    lower = datetime.combine(date_from, time.min) if date_from else None
    # to is inclusive: the window ends at the day after `to` at 00:00 (exclusive).
    upper = (
        datetime.combine(date_to + timedelta(days=1), time.min) if date_to else None
    )

    app_query = db.query(Application)
    if job_id is not None:
        app_query = app_query.filter(Application.job_id == job_id)

    totals: dict[str, float] = {}
    counts: dict[str, int] = {}
    for app in app_query.all():
        changes = (
            db.query(StageChange)
            .filter(StageChange.application_id == app.id)
            .order_by(StageChange.changed_at, StageChange.id)
            .all()
        )
        prev = app.created_at
        for change in changes:
            in_window = (lower is None or change.changed_at >= lower) and (
                upper is None or change.changed_at < upper
            )
            if in_window:
                days = (change.changed_at - prev).total_seconds() / 86400.0
                totals[change.to_stage] = totals.get(change.to_stage, 0.0) + days
                counts[change.to_stage] = counts.get(change.to_stage, 0) + 1
            prev = change.changed_at

    return [
        {"stage": stage, "avg_days": round(totals[stage] / counts[stage], 2)}
        for stage in STAGES
        if stage in counts
    ]


def _offer_acceptance_rate(db: Session, job_id: int | None) -> float | None:
    """Fraction of ever-offer applications that are now hired; None if never any offer."""
    ever_in_offer = (
        db.query(StageChange.application_id)
        .filter(StageChange.to_stage == "offer")
        .distinct()
        .subquery()
    )
    query = db.query(Application).join(
        ever_in_offer, Application.id == ever_in_offer.c.application_id
    )
    if job_id is not None:
        query = query.filter(Application.job_id == job_id)
    applications = query.all()
    if not applications:
        return None
    hired = sum(1 for app in applications if app.stage == "hired")
    return round(hired / len(applications), 3)


def _average_score_per_job(
    db: Session, job_id: int | None
) -> list[dict]:
    """Mean submitted scorecard score per job; jobs appear even with avg_score None."""
    jobs_query = db.query(JobOpening).order_by(JobOpening.id)
    if job_id is not None:
        jobs_query = jobs_query.filter(JobOpening.id == job_id)

    rows = []
    for job in jobs_query.all():
        candidates = (
            db.query(func.count(Application.id))
            .filter(Application.job_id == job.id)
            .scalar()
            or 0
        )
        scorecards = (
            db.query(Scorecard)
            .join(Interview, Scorecard.interview_id == Interview.id)
            .join(Application, Interview.application_id == Application.id)
            .filter(Application.job_id == job.id, Scorecard.submitted_at.isnot(None))
            .all()
        )
        card_means = []
        for scorecard in scorecards:
            scores = [
                rating["score"]
                for rating in (scorecard.ratings or [])
                if isinstance(rating, dict) and rating.get("score") is not None
            ]
            if scores:
                card_means.append(sum(scores) / len(scores))
        avg_score = round(sum(card_means) / len(card_means), 2) if card_means else None
        rows.append(
            {
                "job_id": job.id,
                "job_title": job.title,
                "candidates": candidates,
                "avg_score": avg_score,
            }
        )
    return rows


def _candidate_count(db: Session, job_id: int | None) -> int:
    query = db.query(func.count(func.distinct(Application.candidate_id)))
    if job_id is not None:
        query = query.filter(Application.job_id == job_id)
    return query.scalar() or 0


@router.get("/overview")
def get_metrics_overview(
    job_id: Annotated[str | None, Query()] = None,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    db: Annotated[Session, Depends(get_db)] = None,  # type: ignore[assignment]
    now: Annotated[datetime | None, Depends(_now)] = None,
) -> dict:
    """Dashboard metrics; optional job_id (int id or exact title) and from/to filters."""
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(
            status_code=422, detail="from must be on or before to"
        )
    resolved_job = _resolve_job(db, job_id) if job_id else None
    scoped_job_id = resolved_job.id if resolved_job else None
    return {
        "open_jobs_count": _open_jobs_count(db) if scoped_job_id is None else (
            1 if resolved_job is not None and resolved_job.status == "open" else 0
        ),
        "active_candidates_count": _active_candidates(db, scoped_job_id),
        "interviews_this_week": _interviews_this_week(db, scoped_job_id, now),
        "offer_acceptance_rate": _offer_acceptance_rate(db, scoped_job_id),
        "stages": _stage_counts(db, scoped_job_id),
        "avg_days_per_stage": _avg_days_per_stage(db, scoped_job_id, date_from, date_to),
        "average_score_per_job": _average_score_per_job(db, scoped_job_id),
    }