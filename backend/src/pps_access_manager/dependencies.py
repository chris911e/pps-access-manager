"""FastAPI dependencies shared by the routers."""

from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .browser_sessions import get_session_user
from .config import get_settings
from .database import get_db
from .logs import set_user
from .models import Role, User
from .security import TokenType, decode_token, unauthorized

settings = get_settings()
# auto_error=False: get_current_user also accepts the session cookie.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def get_client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


ClientIp = Annotated[str, Depends(get_client_ip)]


def is_from_own_pages(
    x_requested_with: Annotated[str | None, Header(include_in_schema=False)] = None,
) -> bool:
    """Whether the request comes from this service's own pages.

    Browsers let other sites send this header only if we allow it (CORS), and we don't.
    Together with the SameSite cookie, this prevents cross-site request forgery.
    """
    return x_requested_with is not None


FromOwnPages = Annotated[bool, Depends(is_from_own_pages)]


def require_own_pages(from_own_pages: FromOwnPages) -> None:
    if not from_own_pages:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Missing X-Requested-With header")


def get_token_user(db: Session, token: str, token_type: TokenType) -> tuple[User, UUID | None]:
    """Return the token's user, and the project it was issued to, if any."""
    payload = decode_token(token, token_type)
    user = db.get(User, payload.sub)
    if user is None or not user.is_active:
        raise unauthorized("User not found or inactive")
    if payload.ver != user.token_version:
        raise unauthorized("Invalid or expired token")
    return user, payload.cid


def get_current_user(
    request: Request,
    token: Annotated[str | None, Depends(oauth2_scheme)],
    from_own_pages: FromOwnPages,
    db: DbSession,
) -> User:
    """The user of the bearer token or, on this service's own pages, of the session cookie."""
    if token is not None:
        user, _ = get_token_user(db, token, "access")
        set_user(user.email)
        return user
    cookie = request.cookies.get(settings.session_cookie_name)
    if cookie and from_own_pages:
        user = get_session_user(db, cookie)
        if user is not None and user.is_active:
            set_user(user.email)
            return user
    raise unauthorized("Not logged in")


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_current_admin(user: CurrentUser) -> User:
    # The role comes from the database, not the token, so role changes apply immediately.
    if user.role != Role.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required")
    return user


CurrentAdmin = Annotated[User, Depends(get_current_admin)]
