import logging
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_engine
from .models import Role, User
from .security import hash_password

logger = logging.getLogger("uvicorn.error")


def seed_accounts(
    engine: Annotated[Engine, Depends(get_engine, scope="lifespan")],
) -> Iterator[None]:
    """Lifespan dependency: create the configured admin and test accounts if they are missing."""
    s = get_settings()
    if s.admin_email and s.admin_password:
        _ensure_account(engine, s.admin_username, s.admin_email, s.admin_password, Role.ADMIN)
    if s.test_user_email and s.test_user_password:
        _ensure_account(
            engine, s.test_user_username, s.test_user_email, s.test_user_password, Role.USER
        )
    yield


def _ensure_account(engine: Engine, username: str, email: str, password: str, role: Role) -> None:
    with Session(engine) as db:
        matches = db.scalars(
            select(User).where(or_(User.username == username, User.email == email))
        ).all()
        account = next((user for user in matches if user.username == username), None)
        if account:
            # Existing accounts are kept as they are, except that the admin must be an admin.
            if role == Role.ADMIN and account.role != Role.ADMIN:
                account.role = Role.ADMIN
                db.commit()
                logger.info("Gave the admin role to existing account %r", username)
            return
        if matches:
            logger.warning("Account %r not created: its email belongs to another user", username)
            return
        db.add(
            User(username=username, email=email, hashed_password=hash_password(password), role=role)
        )
        try:
            db.commit()
        except IntegrityError:
            # Another worker created the account at the same time.
            db.rollback()
            return
        logger.info("Created account %r with role %r", username, role.value)
