"""Logins on this service's own pages, held in a cookie."""

import logging
from datetime import UTC, datetime, timedelta

from fastapi import Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .config import get_settings
from .models import BrowserSession, User
from .security import hash_secret, new_secret

settings = get_settings()
logger = logging.getLogger(__name__)


def start_session(db: Session, user: User, response: Response) -> None:
    now = datetime.now(UTC)
    lifetime = timedelta(hours=settings.session_expire_hours)
    token = new_secret()
    db.execute(delete(BrowserSession).where(BrowserSession.expires_at <= now))
    db.add(
        BrowserSession(token_hash=hash_secret(token), user_id=user.id, expires_at=now + lifetime)
    )
    db.commit()
    response.set_cookie(
        settings.session_cookie_name,
        token,
        max_age=int(lifetime.total_seconds()),
        httponly=True,  # scripts can't read it
        samesite="strict",  # other sites can't make the browser send it
        secure=settings.cookie_secure,
    )


def get_session_user(db: Session, token: str) -> User | None:
    return db.scalar(
        select(User)
        .join(BrowserSession, BrowserSession.user_id == User.id)
        .where(
            BrowserSession.token_hash == hash_secret(token),
            BrowserSession.expires_at > datetime.now(UTC),
        )
    )


def end_session(db: Session, token: str | None, response: Response) -> None:
    if token:
        if user := get_session_user(db, token):
            logger.info("%s signed out", user.email)
        db.execute(delete(BrowserSession).where(BrowserSession.token_hash == hash_secret(token)))
        db.commit()
    response.delete_cookie(
        settings.session_cookie_name,
        httponly=True,
        samesite="strict",
        secure=settings.cookie_secure,
    )
