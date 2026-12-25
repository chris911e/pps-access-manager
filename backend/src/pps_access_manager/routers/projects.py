from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from .. import projects
from ..dependencies import DbSession, get_current_admin
from ..models import Project
from ..schemas import ProjectCreate, ProjectRead, ProjectUpdate

# Admin only: the dependency applies to every endpoint in this file.
router = APIRouter(prefix="/projects", tags=["projects"], dependencies=[Depends(get_current_admin)])


def get_target_project(project_id: UUID, db: DbSession) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    return project


TargetProject = Annotated[Project, Depends(get_target_project)]


@router.get("", response_model=list[ProjectRead])
def list_projects(db: DbSession) -> list[Project]:
    """List the projects that users may be sent back to after login, by name."""
    return projects.list_projects(db)


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(data: ProjectCreate, db: DbSession) -> Project:
    """Allow a new address. A project with several addresses needs one entry for each."""
    return projects.save_project(db, Project(), data.model_dump())


@router.patch("/{project_id}", response_model=ProjectRead)
def update_project(project: TargetProject, data: ProjectUpdate, db: DbSession) -> Project:
    return projects.save_project(db, project, data.model_dump(exclude_unset=True))


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project: TargetProject, db: DbSession) -> None:
    """Stop sending users to this address."""
    projects.delete_project(db, project)
