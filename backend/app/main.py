from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.middleware import (
    REQUEST_ID_HEADER,
    NoStoreCacheControlMiddleware,
    RequestIDMiddleware,
)
from app.models import (  # noqa: F401 — registers models with Base
    application,
    candidate,
    interview,
    job_opening,
    resume,
    scorecard,
    stage_change,
)
from app.routers import generate, health, metrics, resumes

app = FastAPI(title="HireIQ API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=[REQUEST_ID_HEADER],
)
app.add_middleware(RequestIDMiddleware)
app.add_middleware(NoStoreCacheControlMiddleware)

app.include_router(health.router)
app.include_router(resumes.router)
app.include_router(generate.router)
app.include_router(metrics.router)
