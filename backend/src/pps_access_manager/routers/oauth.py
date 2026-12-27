import logging
from typing import Annotated
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Form, HTTPException, Request, status
from fastapi.responses import RedirectResponse

from .. import accounts, oauth
from ..dependencies import ClientIp, CurrentUser, DbSession, get_token_user
from ..models import User
from ..schemas import AuthorizeRequest, AuthorizeResponse, RedirectTarget, Token, TokenRequest
from ..security import issue_tokens

router = APIRouter(prefix="/auth", tags=["oauth"])
logger = logging.getLogger(__name__)


@router.get("/authorize", status_code=status.HTTP_302_FOUND, response_class=RedirectResponse)
def authorize(
    request: Request,
    db: DbSession,
    client_id: str | None = None,
    redirect_uri: str | None = None,
    response_type: str | None = None,
    code_challenge: str | None = None,
    code_challenge_method: str | None = None,
    state: str | None = None,
    prompt: str | None = None,
) -> str:
    """Where projects send their users to log in (the OAuth authorization endpoint).

    Shows the login page, or the registration page with `prompt=create`.
    """
    page = "/register" if prompt == "create" else "/login"
    login_page = f"{page}?{urlencode(request.query_params.multi_items())}"
    try:
        project = oauth.check_client(db, client_id, redirect_uri)
    except HTTPException:
        # Never redirect to an address that isn't known. The login page explains the problem.
        return login_page
    error = oauth.find_request_error(response_type, code_challenge, code_challenge_method)
    return oauth.redirect_url(project, state, **error) if error else login_page


@router.get("/authorize/target", response_model=RedirectTarget)
def read_target(
    db: DbSession, client_id: str | None = None, redirect_uri: str | None = None
) -> RedirectTarget:
    """For the login page: check a project's request, and tell where the user will be sent."""
    return RedirectTarget(host=oauth.host_of(oauth.check_client(db, client_id, redirect_uri)))


@router.post("/authorize/approve", response_model=AuthorizeResponse)
def approve(data: AuthorizeRequest, user: CurrentUser, db: DbSession) -> AuthorizeResponse:
    """For the login page: get the address that sends the logged-in user back, with a code."""
    project = oauth.check_client(db, data.client_id, data.redirect_uri)
    code = oauth.create_code(db, user, project, data.code_challenge)
    return AuthorizeResponse(redirect_to=oauth.redirect_url(project, data.state, code=code))


@router.post("/token", response_model=Token)
def token(form: Annotated[TokenRequest, Form()], db: DbSession, client_ip: ClientIp) -> Token:
    """Get a token pair (the OAuth token endpoint). What to send depends on `grant_type`:

    - `authorization_code`: `code`, `redirect_uri`, `client_id` and `code_verifier`
    - `refresh_token`: `refresh_token`, and `client_id` if it came from a code
    - `password` (default): `username`, which is the email, and `password`
    """
    try:
        user, client_id = _authenticate_grant(form, db, client_ip)
    except HTTPException as exc:
        too_many = exc.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        raise oauth.OAuthError(
            "temporarily_unavailable" if too_many else "invalid_grant",
            exc.detail,
            exc.status_code if too_many else status.HTTP_400_BAD_REQUEST,
            exc.headers if too_many else None,
        ) from exc
    logger.info(
        "Issued tokens to %s with grant type %s for project %s",
        user.email,
        form.grant_type,
        client_id,
    )
    return issue_tokens(user, client_id)


def _authenticate_grant(
    form: TokenRequest, db: DbSession, client_ip: str
) -> tuple[User, UUID | None]:
    """Return the user to issue tokens for, and the project they are for, if any."""
    match form.grant_type:
        case "authorization_code":
            code, uri, client_id, verifier = _require(
                form, "code", "redirect_uri", "client_id", "code_verifier"
            )
            return oauth.redeem_code(db, code, client_id, uri, verifier)
        case "refresh_token":
            (refresh_token,) = _require(form, "refresh_token")
            user, client_id = get_token_user(db, refresh_token, "refresh")
            if client_id is not None:
                # Only the project a token was issued to may use it, and only while it exists.
                project = oauth.find_project(db, form.client_id)
                if project is None or project.id != client_id:
                    raise oauth.OAuthError("invalid_grant", "Token was issued to another project")
            return user, client_id
        case "password":
            email, password = _require(form, "username", "password")
            return accounts.authenticate(db, email, password, client_ip), None
        case _:
            raise oauth.OAuthError("unsupported_grant_type", "This grant_type is not supported")


def _require(form: TokenRequest, *names: str) -> list[str]:
    missing = [name for name in names if not getattr(form, name)]
    if missing:
        raise oauth.OAuthError("invalid_request", f"Missing: {', '.join(missing)}")
    return [getattr(form, name) for name in names]
