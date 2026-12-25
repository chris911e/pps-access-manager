"""Serves the built frontend, so that pages and API share one origin and one container."""

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse, RedirectResponse

from ..config import get_settings

router = APIRouter(include_in_schema=False)
settings = get_settings()


@router.get("/")
def index() -> RedirectResponse:
    return RedirectResponse("/login")


@router.get("/login")
@router.get("/register")
@router.get("/admin")
def page() -> FileResponse:
    # One HTML file for all pages: the script picks the page from the address.
    path = settings.frontend_dir / "index.html"
    if not path.is_file():
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Frontend is not built. Run `make build` first."
        )
    return FileResponse(path)
