from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from .. import accounts, registration_keys
from ..browser_sessions import end_session, start_session
from ..config import get_settings
from ..dependencies import ClientIp, DbSession, require_own_pages
from ..models import User
from ..schemas import LoginForm, RegisterRequest, UserRead

router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, db: DbSession) -> User:
    """Create a new user account. Requires a valid registration key."""
    # Check the key first, so that people without one can't find out which accounts exist.
    if not registration_keys.use_key(db, data.registration_key):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Registration key is invalid, expired or already used"
        )
    return accounts.create_user(db, data.username, data.email, data.password)


@router.post("/session", response_model=UserRead, dependencies=[Depends(require_own_pages)])
def create_session(data: LoginForm, db: DbSession, client_ip: ClientIp, response: Response) -> User:
    """Log in on this service's own pages. Sets a session cookie."""
    user = accounts.authenticate(db, data.username, data.password, client_ip)
    start_session(db, user, response)
    return user


@router.delete(
    "/session",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_own_pages)],
)
def delete_session(request: Request, db: DbSession, response: Response) -> None:
    """Log out of this service's own pages."""
    end_session(db, request.cookies.get(settings.session_cookie_name), response)
