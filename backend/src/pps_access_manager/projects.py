"""Projects that send their users here to log in."""

import logging
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import AuthCode, Project

logger = logging.getLogger(__name__)


def list_projects(db: Session) -> list[Project]:
    return list(db.scalars(select(Project).order_by(func.lower(Project.name), Project.id)))


def save_project(db: Session, project: Project, changes: dict[str, Any]) -> Project:
    """Apply the changes to a new or existing project and store it."""
    for name, value in changes.items():
        setattr(project, name, value)
    db.add(project)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Another project already uses this address"
        ) from exc
    logger.info("Saved project %r with address %r", project.name, project.redirect_uri)
    return project


def delete_project(db: Session, project: Project) -> None:
    db.execute(delete(AuthCode).where(AuthCode.project_id == project.id))
    db.delete(project)
    db.commit()
    logger.info("Deleted project %r", project.name)
