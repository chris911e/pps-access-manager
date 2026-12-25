from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status

from .. import registration_keys
from ..dependencies import DbSession, get_current_admin
from ..models import RegistrationKey
from ..schemas import (
    RegistrationKeyCreate,
    RegistrationKeyCreated,
    RegistrationKeyRead,
    RegistrationKeyUpdate,
)

# Admin only: the dependency applies to every endpoint in this file.
router = APIRouter(
    prefix="/auth/key", tags=["registration keys"], dependencies=[Depends(get_current_admin)]
)

KeyId = Annotated[int, Path(ge=1, le=2**31 - 1)]


def not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "No active registration key with this id")


@router.post("", response_model=RegistrationKeyCreated, status_code=status.HTTP_201_CREATED)
def create_key(db: DbSession, data: RegistrationKeyCreate | None = None) -> RegistrationKeyCreated:
    """Generate a single-use key that lets one person register. The body is optional."""
    data = data or RegistrationKeyCreate()
    key, entry = registration_keys.create_key(db, data.note, data.expires_in_days)
    return RegistrationKeyCreated(key=key, **RegistrationKeyRead.model_validate(entry).model_dump())


@router.get("", response_model=list[RegistrationKeyRead])
def list_keys(db: DbSession) -> list[RegistrationKey]:
    """List active (unused and unexpired) keys, newest first.

    The keys themselves are not included, because only their hashes are stored.
    """
    return registration_keys.list_active_keys(db)


@router.patch("/{key_id}", response_model=RegistrationKeyRead)
def update_key(key_id: KeyId, data: RegistrationKeyUpdate, db: DbSession) -> RegistrationKey:
    """Change the note or expiry of an active key."""
    entry = registration_keys.update_key(db, key_id, data.model_dump(exclude_unset=True))
    if entry is None:
        raise not_found()
    return entry


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel_key(key_id: KeyId, db: DbSession) -> None:
    """Cancel an active key, so it can no longer be used."""
    if not registration_keys.cancel_key(db, key_id):
        raise not_found()
