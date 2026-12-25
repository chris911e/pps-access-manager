"""User accounts: signing in, creating, listing, changing and deleting."""

import base64
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import get_settings
from .models import AuthCode, BrowserSession, Role, User
from .security import dummy_password_hash, hash_password, unauthorized, verify_password
from .throttle import login_throttle

settings = get_settings()


def conflict(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, detail)


def is_predefined_admin(user: User) -> bool:
    return user.username == settings.admin_username


def authenticate(db: Session, username: str, password: str, client_ip: str) -> User:
    """Return the active user with these credentials, or raise."""
    key = f"{client_ip}|{username.lower()}"
    if wait := login_throttle.retry_after(key):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many failed logins. Try again later.",
            headers={"Retry-After": str(wait)},
        )
    user = db.scalar(select(User).where(User.username == username))
    valid = verify_password(password, user.hashed_password if user else dummy_password_hash())
    if user is None or not valid:
        login_throttle.record_failure(key)
        raise unauthorized("Incorrect username or password")
    login_throttle.reset(key)
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "User is inactive")
    return user


def _check_available(
    db: Session, username: str | None, email: str | None, ignore: UUID | None = None
) -> None:
    """Raise if a username or email is taken. Ignores case, so "Admin" clashes with "admin"."""
    # Reserved even if unused: the account with this name is given the admin role at startup.
    if username is not None and username.lower() == settings.admin_username.lower():
        raise conflict("Username already registered")
    for column, value in ((User.username, username), (User.email, email)):
        if value is None:
            continue
        owner = db.scalar(select(User.id).where(func.lower(column) == value.lower()))
        if owner is not None and owner != ignore:
            raise conflict(f"{column.key.capitalize()} already registered")


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        # A simultaneous request passed the checks above and was saved first.
        db.rollback()
        raise conflict("Username or email already registered") from exc


def create_user(
    db: Session, username: str, email: str, password: str, role: Role = Role.USER
) -> User:
    _check_available(db, username, email)
    user = User(username=username, email=email, hashed_password=hash_password(password), role=role)
    db.add(user)
    _commit(db)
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
        filters.append(
            or_(
                User.username.icontains(search, autoescape=True),
                User.email.icontains(search, autoescape=True),
            )
        )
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
    if is_predefined_admin(user) and changes.keys() & {"username", "role"}:
        raise conflict("The predefined admin's username and role are set by the server")
    _check_available(db, changes.get("username"), changes.get("email"), ignore=user.id)

    for name, value in changes.items():
        setattr(user, name, value)
    if password is not None:
        user.hashed_password = hash_password(password)
    if password is not None or changes.get("is_active") is False:
        _end_all_logins(db, user)
    _commit(db)
    return user


def delete_user(db: Session, user: User, actor: User) -> None:
    if user.id == actor.id:
        raise conflict("You can't delete your own account")
    if is_predefined_admin(user):
        raise conflict("The predefined admin can't be deleted")
    _end_all_logins(db, user)
    db.flush()
    db.delete(user)
    db.commit()
