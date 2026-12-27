"""User accounts: signing in, creating, listing, changing and deleting."""

import base64
import logging
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import ColumnElement, and_, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import get_settings
from .models import AuthCode, BrowserSession, Role, User
from .security import dummy_password_hash, hash_password, unauthorized, verify_password
from .throttle import login_throttle

settings = get_settings()
logger = logging.getLogger(__name__)


def conflict(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, detail)


def has_email(email: str) -> ColumnElement[bool]:
    """Condition for the user with this email. Ignores case."""
    # The database converts both sides, because SQLite and Python disagree on letters like "Ä".
    return func.lower(User.email) == func.lower(email)


def is_predefined_admin(email: str) -> bool:
    return settings.admin_email is not None and email.lower() == settings.admin_email.lower()


def authenticate(db: Session, email: str, password: str, client_ip: str) -> User:
    """Return the active user with these credentials, or raise."""
    key = f"{client_ip}|{email.lower()}"
    if wait := login_throttle.retry_after(key):
        logger.warning("Login blocked for %d seconds: too many failures", wait)
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many failed logins. Try again later.",
            headers={"Retry-After": str(wait)},
        )
    user = db.scalar(select(User).where(has_email(email)))
    valid = verify_password(password, user.hashed_password if user else dummy_password_hash())
    if user is None or not valid:
        login_throttle.record_failure(key)
        if user:
            logger.warning("Login failed for %s: wrong password", user.email)
        else:
            logger.warning("Login failed: no account with this email")
        raise unauthorized("Incorrect email or password")
    login_throttle.reset(key)
    if not user.is_active:
        logger.warning("Login failed for %s: user is inactive", user.email)
        raise HTTPException(status.HTTP_403_FORBIDDEN, "User is inactive")
    logger.info("Login succeeded for %s", user.email)
    return user


def _check_available(db: Session, email: str, ignore: User | None = None) -> None:
    """Raise if an email is taken by anyone but `ignore`."""
    owner = db.scalar(select(User.id).where(has_email(email)))
    if ignore is not None and owner == ignore.id:
        return
    # Reserved even if unused: the account with this email is given the admin role at startup.
    if owner is not None or is_predefined_admin(email):
        raise conflict("Email already registered")


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        # A simultaneous request passed the checks above and was saved first.
        db.rollback()
        raise conflict("Email already registered") from exc


def create_user(db: Session, email: str, password: str, role: Role = Role.USER) -> User:
    _check_available(db, email)
    user = User(email=email, hashed_password=hash_password(password), role=role)
    db.add(user)
    _commit(db)
    logger.info("Created user %s with role %s", email, role.value)
    return user


def _encode_cursor(user: User) -> str:
    return base64.urlsafe_b64encode(f"{user.created_at.isoformat()}|{user.id}".encode()).decode()


def _decode_cursor(cursor: str) -> tuple[datetime, UUID]:
    try:
        created_at, user_id = base64.urlsafe_b64decode(cursor.encode()).decode().split("|")
        return datetime.fromisoformat(created_at), UUID(user_id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid cursor") from exc


def list_users(
    db: Session,
    *,
    limit: int,
    cursor: str | None = None,
    search: str | None = None,
    role: Role | None = None,
    is_active: bool | None = None,
) -> tuple[list[User], str | None, int | None]:
    """Return one page of users (newest first), the next page's cursor and the total.

    Pages continue after the last user seen instead of skipping rows, so late pages are as fast
    as the first, and users created meanwhile don't shift the pages. The total needs a count over
    all matches, so it is only worked out for the first page.
    """
    filters = []
    if search:
        filters.append(User.email.icontains(search, autoescape=True))
    if role is not None:
        filters.append(User.role == role)
    if is_active is not None:
        filters.append(User.is_active == is_active)

    query = select(User).where(*filters)
    total = None
    if cursor:
        created_at, user_id = _decode_cursor(cursor)
        query = query.where(
            or_(
                User.created_at < created_at,
                and_(User.created_at == created_at, User.id < user_id),
            )
        )
    else:
        total = db.scalar(select(func.count()).select_from(User).where(*filters))

    # One extra row tells whether there is a next page.
    query = query.order_by(User.created_at.desc(), User.id.desc()).limit(limit + 1)
    users = list(db.scalars(query))
    next_cursor = _encode_cursor(users[limit - 1]) if len(users) > limit else None
    return users[:limit], next_cursor, total


def _end_all_logins(db: Session, user: User) -> None:
    """Invalidate the user's tokens, browser sessions and auth codes, without committing."""
    user.token_version += 1
    for table in (BrowserSession, AuthCode):
        db.execute(delete(table).where(table.user_id == user.id))


def update_user(db: Session, user: User, changes: dict[str, Any], actor: User) -> User:
    """Apply an admin's changes. Unchanged values are ignored."""
    password = changes.pop("password", None)
    changes = {name: value for name, value in changes.items() if getattr(user, name) != value}

    # An admin can't remove their own access, so there is always at least one admin left.
    if user.id == actor.id and changes.keys() & {"role", "is_active"}:
        raise conflict("You can't change your own role or deactivate yourself")
    email = user.email
    if is_predefined_admin(email) and (
        "role" in changes or not is_predefined_admin(changes.get("email", email))
    ):
        raise conflict("The predefined admin's email and role are set by the server")
    if "email" in changes:
        _check_available(db, changes["email"], ignore=user)

    for name, value in changes.items():
        setattr(user, name, value)
    if password is not None:
        user.hashed_password = hash_password(password)
    if password is not None or changes.get("is_active") is False:
        _end_all_logins(db, user)
    _commit(db)
    changed = [f"{name}={value}" for name, value in changes.items()]
    if password is not None:
        changed.append("new password")
    if changed:
        logger.info("Changed user %s: %s", email, ", ".join(changed))
    return user


def delete_user(db: Session, user: User, actor: User) -> None:
    if user.id == actor.id:
        raise conflict("You can't delete your own account")
    if is_predefined_admin(user.email):
        raise conflict("The predefined admin can't be deleted")
    _end_all_logins(db, user)
    db.flush()
    db.delete(user)
    db.commit()
    logger.info("Deleted user %s", user.email)
