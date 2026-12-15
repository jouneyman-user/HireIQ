from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.models import (  # noqa: F401 — registers models with Base
    application,
    candidate,
    interview,
    job_opening,
    resume,
    scorecard,
    stage_change,
)
from app.routers import generate, health, metrics, resumes, version

app = FastAPI(title="HireIQ API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(resumes.router)
app.include_router(generate.router)
app.include_router(metrics.router)
app.include_router(version.router)
