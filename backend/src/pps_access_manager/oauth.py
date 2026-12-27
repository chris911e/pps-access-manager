"""Signing users in to projects.

This is the OAuth 2.0 authorization code flow (RFC 6749) with PKCE (RFC 7636). The address the
user returns to carries only a short-lived, single-use code, never a token. Exchanging the code
needs the verifier, which never leaves the project that started the login, so a stolen code is
useless. PKCE is required for everyone, which is why there are no client secrets.
"""

import logging
import re
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode, urlsplit
from uuid import UUID

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import delete
from sqlalchemy.orm import Session

from .models import AuthCode, Project, User
from .schemas import CODE_CHALLENGE_PATTERN
from .security import hash_secret, new_secret, pkce_challenge

logger = logging.getLogger(__name__)

CODE_LIFETIME = timedelta(seconds=60)


class OAuthError(Exception):
    """An error in the format OAuth libraries expect (RFC 6749, section 5.2)."""

    def __init__(
        self,
        error: str,
        description: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        headers: dict[str, str] | None = None,
    ):
        self.error = error
        self.description = description
        self.status_code = status_code
        self.headers = headers


def oauth_error_response(_: Request, exc: OAuthError) -> JSONResponse:
    logger.warning("OAuth request refused: %s (%s)", exc.error, exc.description)
    content = {"error": exc.error, "error_description": exc.description}
    return JSONResponse(content, exc.status_code, exc.headers)


def find_project(db: Session, client_id: str | None) -> Project | None:
    try:
        return db.get(Project, UUID(client_id or ""))
    except ValueError:
        return None


def check_client(db: Session, client_id: str | None, redirect_uri: str | None) -> Project:
    """Return the project, if this is exactly its address."""
    project = find_project(db, client_id)
    if project is None:
        logger.warning("Login request refused: unknown client ID %r", client_id)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This project is not known here")
    if redirect_uri != project.redirect_uri:
        logger.warning(
            "Login request refused: %r is not the address of project %r", redirect_uri, project.name
        )
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This redirect address is not allowed")
    return project


def host_of(project: Project) -> str:
    return urlsplit(project.redirect_uri).netloc


def redirect_url(project: Project, state: str | None, **params: str) -> str:
    """The project's address with the given parameters."""
    if state is not None:
        params["state"] = state
    separator = "&" if urlsplit(project.redirect_uri).query else "?"
    return f"{project.redirect_uri}{separator}{urlencode(params)}"


def find_request_error(
    response_type: str | None, code_challenge: str | None, code_challenge_method: str | None
) -> dict[str, str] | None:
    """Check what a project asks for. Returns the error to send back to it, if any."""
    if response_type != "code":
        return {
            "error": "unsupported_response_type",
            "error_description": "response_type must be code",
        }
    valid_challenge = re.fullmatch(CODE_CHALLENGE_PATTERN, code_challenge or "")
    if code_challenge_method != "S256" or not valid_challenge:
        return {
            "error": "invalid_request",
            "error_description": "PKCE is required: code_challenge with code_challenge_method=S256",
        }
    return None


def create_code(db: Session, user: User, project: Project, code_challenge: str) -> str:
    now = datetime.now(UTC)
    code = new_secret()
    db.execute(delete(AuthCode).where(AuthCode.expires_at <= now))
    db.add(
        AuthCode(
            code_hash=hash_secret(code),
            user_id=user.id,
            project_id=project.id,
            redirect_uri=project.redirect_uri,
            code_challenge=code_challenge,
            expires_at=now + CODE_LIFETIME,
        )
    )
    db.commit()
    logger.info("Sending %s back to project %r with a code", user.email, project.name)
    return code


def redeem_code(
    db: Session, code: str, client_id: str, redirect_uri: str, code_verifier: str
) -> tuple[User, UUID]:
    """Return the user a code was issued for, and the project. Any attempt uses the code up."""
    invalid = OAuthError("invalid_grant", "Code is invalid, expired or already used")
    entry = db.get(AuthCode, hash_secret(code))
    if entry is None:
        raise invalid
    user = db.get(User, entry.user_id)
    # Only one of several simultaneous attempts gets to delete the row.
    claimed = db.execute(
        delete(AuthCode)
        .where(AuthCode.code_hash == entry.code_hash, AuthCode.expires_at > datetime.now(UTC))
        .execution_options(synchronize_session=False)
    )
    db.commit()
    if (
        claimed.rowcount != 1
        or str(entry.project_id) != client_id.lower()
        or entry.redirect_uri != redirect_uri
        or entry.code_challenge != pkce_challenge(code_verifier)
        or user is None
        or not user.is_active
    ):
        raise invalid
    return user, entry.project_id
