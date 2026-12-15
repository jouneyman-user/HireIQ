"""Version endpoint exposing the API name and version (issue #150)."""
from fastapi import APIRouter

router = APIRouter()


@router.get("/version", status_code=200)
def version():
    from app.main import app  # imported here to avoid a circular import

    return {"name": app.title, "version": app.version}