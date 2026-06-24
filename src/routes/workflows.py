from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func as sa_func
from sqlalchemy.orm import selectinload

from src.database import get_db
from src.models.workflow import Workflow, WorkflowStep, WorkflowVersion
from src.schemas.workflow import WorkflowCreate, WorkflowResponse, WorkflowUpdate, WorkflowVersionResponse
from src.auth.security import get_current_user_id

router = APIRouter(prefix="/workflows", tags=["workflows"])


@router.get("/", response_model=list[WorkflowResponse])
async def list_workflows(
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[Workflow]:
    """List all workflows owned by the current user."""
    result = await db.execute(
        select(Workflow).where(Workflow.owner_id == user_id).order_by(Workflow.created_at.desc())
    )
    return list(result.scalars().all())


@router.post("/", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def create_workflow(
    data: WorkflowCreate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> Workflow:
    """Create a new workflow with optional steps."""
    workflow = Workflow(name=data.name, description=data.description, owner_id=user_id, config=data.config)
    for step_data in data.steps:
        step = WorkflowStep(**step_data.model_dump())
        workflow.steps.append(step)
    db.add(workflow)
    await db.flush()
    return workflow


@router.get("/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> Workflow:
    """Get a specific workflow by ID."""
    result = await db.execute(
        select(Workflow)
        .options(selectinload(Workflow.steps))
        .where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow


@router.patch("/{workflow_id}", response_model=WorkflowResponse)
async def update_workflow(
    workflow_id: int,
    data: WorkflowUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> Workflow:
    """Update an existing workflow and create a version snapshot."""
    result = await db.execute(
        select(Workflow)
        .options(selectinload(Workflow.steps))
        .where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Snapshot current state before applying changes
    version_result = await db.execute(
        select(sa_func.coalesce(sa_func.max(WorkflowVersion.version_number), 0))
        .where(WorkflowVersion.workflow_id == workflow_id)
    )
    next_version = version_result.scalar() + 1

    steps_data = [
        {"name": s.name, "step_type": s.step_type, "config": s.config, "order": s.order}
        for s in workflow.steps
    ]

    version = WorkflowVersion(
        workflow_id=workflow.id,
        version_number=next_version,
        name=workflow.name,
        description=workflow.description,
        status=workflow.status,
        config=workflow.config,
        steps_snapshot={"steps": steps_data},
        changed_by=user_id,
    )
    db.add(version)

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(workflow, field, value)

    workflow.version = next_version
    await db.flush()
    return workflow


@router.get("/{workflow_id}/versions", response_model=list[WorkflowVersionResponse])
async def list_workflow_versions(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    _user_id: int = Depends(get_current_user_id),
) -> list[WorkflowVersion]:
    """List version history for a workflow."""
    result = await db.execute(
        select(WorkflowVersion)
        .where(WorkflowVersion.workflow_id == workflow_id)
        .order_by(WorkflowVersion.version_number.desc())
    )
    versions = list(result.scalars().all())
    if not versions:
        raise HTTPException(status_code=404, detail="No versions found for this workflow")
    return versions


@router.get("/{workflow_id}/versions/{version_number}", response_model=WorkflowVersionResponse)
async def get_workflow_version(
    workflow_id: int,
    version_number: int,
    db: AsyncSession = Depends(get_db),
    _user_id: int = Depends(get_current_user_id),
) -> WorkflowVersion:
    """Get a specific version of a workflow."""
    result = await db.execute(
        select(WorkflowVersion)
        .where(
            WorkflowVersion.workflow_id == workflow_id,
            WorkflowVersion.version_number == version_number,
        )
    )
    version = result.scalar_one_or_none()
    if not version:
        raise HTTPException(status_code=404, detail="Version not found")
    return version


@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workflow(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> None:
    """Delete a workflow."""
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    await db.delete(workflow)
