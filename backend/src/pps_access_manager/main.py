from fastapi import Depends, FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import DataError

from .config import get_settings
from .headers import add_security_headers
from .logs import configure_logging, log_request
from .oauth import OAuthError, oauth_error_response
from .routers import auth, docs, keys, oauth, pages, projects, users
from .seed import seed_accounts

settings = get_settings()
# Here too, because the Docker image starts uvicorn directly, with uvicorn's own log format.
configure_logging()


def invalid_data_response(_: Request, exc: DataError) -> JSONResponse:
    """For text that the database can't process: PostgreSQL refuses null characters."""
    return JSONResponse({"detail": "Invalid input"}, status.HTTP_422_UNPROCESSABLE_CONTENT)


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Authentication service with login pages, an admin dashboard and JWTs.",
    docs_url=None,  # served by the docs router instead
    dependencies=[Depends(seed_accounts, scope="lifespan")],
)
app.middleware("http")(add_security_headers)
app.middleware("http")(log_request)  # added last, so it runs first and covers everything
app.add_exception_handler(OAuthError, oauth_error_response)
app.add_exception_handler(DataError, invalid_data_response)

app.include_router(auth.router)
app.include_router(oauth.router)
app.include_router(keys.router)
app.include_router(users.router)
app.include_router(users.admin_router)
app.include_router(projects.router)
app.include_router(docs.router)
app.include_router(pages.router)
app.mount("/assets", StaticFiles(directory=settings.frontend_dir / "assets", check_dir=False))


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
