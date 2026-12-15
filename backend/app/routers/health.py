import time
from datetime import UTC, datetime

from fastapi import APIRouter

router = APIRouter()

_START_MONOTONIC = time.monotonic()


@router.get("/health", status_code=200)
def health_check():
    return {
        "status": "ok",
        "timestamp": datetime.now(UTC).isoformat(),
        "uptime_seconds": int(time.monotonic() - _START_MONOTONIC),
    }
