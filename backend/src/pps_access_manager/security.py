"""Password hashing, random secrets and JWTs. Nothing here touches the database."""

import base64
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Literal
from uuid import UUID

import jwt
from fastapi import HTTPException, status

from .config import get_settings
from .models import User
from .schemas import Token, TokenPayload

settings = get_settings()

TokenType = Literal["access", "refresh"]

# Passwords use PBKDF2 with SHA-512: salted, and repeated to make guessing slow. A single SHA-512
# would be too fast to be safe. Hashes record their iteration count, so it can be raised later.
PASSWORD_SCHEME = "pbkdf2_sha512"
PASSWORD_ITERATIONS = 220_000


def _pbkdf2_sha512(password: str, salt: bytes, iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac("sha512", password.encode(), salt, iterations)


def hash_password(password: str) -> str:
    """Return "scheme$iterations$salt$hash", with salt and hash in base64."""
    salt = secrets.token_bytes(16)
    digest = _pbkdf2_sha512(password, salt, PASSWORD_ITERATIONS)
    encoded = (base64.b64encode(part).decode() for part in (salt, digest))
    return "$".join([PASSWORD_SCHEME, str(PASSWORD_ITERATIONS), *encoded])


def verify_password(password: str, hashed: str) -> bool:
    try:
        scheme, iterations, salt, digest = hashed.split("$")
        if scheme != PASSWORD_SCHEME:
            return False
        expected = base64.b64decode(digest, validate=True)
        actual = _pbkdf2_sha512(password, base64.b64decode(salt, validate=True), int(iterations))
    except ValueError:  # not a hash in our format
        return False
    return hmac.compare_digest(actual, expected)


@lru_cache
def dummy_password_hash() -> str:
    """Checked when a username does not exist, so that response times don't reveal that."""
    return hash_password(secrets.token_urlsafe(16))


def new_secret() -> str:
    """A random value for registration keys, session cookies and auth codes."""
    return secrets.token_urlsafe(32)


def hash_secret(secret: str) -> str:
    # A fast hash is safe here, unlike for passwords: secrets are 256 random bits, not guessable.
    return hashlib.sha256(secret.encode()).hexdigest()


def pkce_challenge(verifier: str) -> str:
    """The S256 code challenge from RFC 7636."""
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"}
    )


def create_token(user: User, token_type: TokenType, client_id: UUID | None = None) -> str:
    now = datetime.now(UTC)
    lifetime = (
        timedelta(minutes=settings.access_token_expire_minutes)
        if token_type == "access"
        else timedelta(days=settings.refresh_token_expire_days)
    )
    payload = {
        "sub": str(user.id),
        "type": token_type,
        "ver": user.token_version,
        "iat": now,
        "exp": now + lifetime,
    }
    if client_id is not None:
        payload["cid"] = str(client_id)
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def issue_tokens(user: User, client_id: UUID | None = None) -> Token:
    """Create a token pair. `client_id` is the project it is for, if any."""
    return Token(
        access_token=create_token(user, "access", client_id),
        refresh_token=create_token(user, "refresh", client_id),
        expires_in=settings.access_token_expire_minutes * 60,
    )


def decode_token(token: str, expected_type: TokenType) -> TokenPayload:
    try:
        data = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        payload = TokenPayload.model_validate(data)
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise unauthorized("Invalid or expired token") from exc
    if payload.type != expected_type:
        raise unauthorized("Invalid or expired token")
    return payload
