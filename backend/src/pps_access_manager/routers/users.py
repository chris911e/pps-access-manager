from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from .. import accounts
from ..dependencies import CurrentAdmin, CurrentUser, DbSession, get_current_admin
from ..models import Role, User
from ..schemas import UserCreate, UserPage, UserRead, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])
# Admin only: the dependency applies to every endpoint added to this router.
admin_router = APIRouter(
    prefix="/users", tags=["users (admin)"], dependencies=[Depends(get_current_admin)]
)


@router.get("/me", response_model=UserRead)
def read_me(user: CurrentUser) -> User:
    """Return the currently authenticated user."""
    return user


def get_target_user(user_id: UUID, db: DbSession) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return user


TargetUser = Annotated[User, Depends(get_target_user)]


@admin_router.get("", response_model=UserPage)
def list_users(
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
    search: Annotated[str | None, Query(max_length=64)] = None,
    role: Role | None = None,
    is_active: bool | None = None,
) -> UserPage:
    """List users, newest first. `search` looks for text in the username and email."""
    users, next_cursor, total = accounts.list_users(
        db, limit=limit, cursor=cursor, search=search, role=role, is_active=is_active
    )
    items = [UserRead.model_validate(user) for user in users]
    return UserPage(items=items, next_cursor=next_cursor, total=total)


@admin_router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreate, db: DbSession) -> User:
    """Create a user without a registration key."""
    return accounts.create_user(db, data.username, data.email, data.password, data.role)


@admin_router.get("/{user_id}", response_model=UserRead)
def read_user(user: TargetUser) -> User:
    return user


@admin_router.patch("/{user_id}", response_model=UserRead)
def update_user(user: TargetUser, data: UserUpdate, admin: CurrentAdmin, db: DbSession) -> User:
    """Change a user. A new password or deactivation logs them out everywhere."""
    return accounts.update_user(db, user, data.model_dump(exclude_unset=True), actor=admin)


@admin_router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user: TargetUser, admin: CurrentAdmin, db: DbSession) -> None:
    accounts.delete_user(db, user, actor=admin)
