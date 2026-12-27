"""Single-use keys that let people register."""

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .config import get_settings
from .models import RegistrationKey
from .security import hash_secret, new_secret

settings = get_settings()
logger = logging.getLogger(__name__)


def _is_active() -> tuple:
    return RegistrationKey.used_at.is_(None), RegistrationKey.expires_at > datetime.now(UTC)


def create_key(
    db: Session, note: str | None = None, expires_in_days: int | None = None
) -> tuple[str, RegistrationKey]:
    """Store a new key and return it in plain text with its database entry."""
    key = new_secret()
    now = datetime.now(UTC)
    days = settings.registration_key_expire_days if expires_in_days is None else expires_in_days
    entry = RegistrationKey(
        key_hash=hash_secret(key), note=note, created_at=now, expires_at=now + timedelta(days=days)
    )
    db.add(entry)
    db.commit()
    logger.info("Created registration key %d, valid for %d days", entry.id, days)
    return key, entry


def list_active_keys(db: Session) -> list[RegistrationKey]:
    """Return the unused, unexpired keys, newest first."""
    query = (
        select(RegistrationKey)
        .where(*_is_active())
        .order_by(RegistrationKey.created_at.desc(), RegistrationKey.id.desc())
    )
    return list(db.scalars(query))


def _update_active(db: Session, *conditions: Any, **values: Any) -> bool:
    """Change a key only if it is still active, in one step. Does not commit."""
    result = db.execute(
        update(RegistrationKey)
        .where(*conditions, *_is_active())
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    return result.rowcount == 1


def update_key(db: Session, key_id: int, changes: dict[str, Any]) -> RegistrationKey | None:
    """Change an active key's note or expiry. Returns None if there is no such active key."""
    changes = dict(changes)
    if (days := changes.pop("expires_in_days", None)) is not None:
        changes["expires_at"] = datetime.now(UTC) + timedelta(days=days)
    if changes and not _update_active(db, RegistrationKey.id == key_id, **changes):
        return None
    db.commit()
    if changes:
        logger.info("Changed registration key %d: %s", key_id, ", ".join(changes))
    return db.scalar(select(RegistrationKey).where(RegistrationKey.id == key_id, *_is_active()))


def cancel_key(db: Session, key_id: int) -> bool:
    """Expire an active key immediately. Returns False if there is no such active key.

    The entry is kept, because SQLite could give a deleted entry's ID to a new key.
    """
    cancelled = _update_active(db, RegistrationKey.id == key_id, expires_at=datetime.now(UTC))
    db.commit()
    if cancelled:
        logger.info("Cancelled registration key %d", key_id)
    return cancelled


def use_key(db: Session, key: str) -> bool:
    """Mark a valid key as used, without committing. Returns False if it is not valid.

    The caller commits it together with the new user; if registration fails, the key stays unused.
    """
    used = _update_active(
        db, RegistrationKey.key_hash == hash_secret(key), used_at=datetime.now(UTC)
    )
    if not used:
        logger.warning("Registration refused: key is invalid, expired or already used")
    return used
