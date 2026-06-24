from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from src.database import get_db
from src.models.workflow import Workflow, WorkflowDependency, WorkflowStep
from src.schemas.workflow import (
    WorkflowCreate,
    WorkflowDependencyCreate,
    WorkflowDependencyResponse,
    WorkflowResponse,
    WorkflowUpdate,
)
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
    """Update an existing workflow."""
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(workflow, field, value)

    await db.flush()
    return workflow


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


# ---------------------------------------------------------------------------
# Workflow Dependencies
# ---------------------------------------------------------------------------


@router.post(
    "/{workflow_id}/dependencies",
    response_model=WorkflowDependencyResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_dependency(
    workflow_id: int,
    data: WorkflowDependencyCreate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> WorkflowDependency:
    """Add a dependency so that *workflow_id* waits for another workflow.

    The ``depends_on_id`` workflow must complete before *workflow_id* can be
    executed by the engine.
    """
    if workflow_id != data.workflow_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="workflow_id in path and body must match.",
        )

    if data.workflow_id == data.depends_on_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A workflow cannot depend on itself.",
        )

    # Verify the primary workflow exists and belongs to the current user
    result = await db.execute(
        select(Workflow).where(Workflow.id == data.workflow_id, Workflow.owner_id == user_id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Verify the upstream workflow exists (any owner is fine — the engine
    # will respect cross-team dependencies)
    upstream = await db.execute(
        select(Workflow).where(Workflow.id == data.depends_on_id)
    )
    if not upstream.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Upstream workflow not found")

    # Prevent duplicate edges
    existing = await db.execute(
        select(WorkflowDependency).where(
            WorkflowDependency.workflow_id == data.workflow_id,
            WorkflowDependency.depends_on_id == data.depends_on_id,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This dependency already exists.",
        )

    dep = WorkflowDependency(
        workflow_id=data.workflow_id,
        depends_on_id=data.depends_on_id,
        created_by=user_id,
    )
    db.add(dep)
    await db.flush()
    return dep


@router.get(
    "/{workflow_id}/dependencies",
    response_model=list[WorkflowDependencyResponse],
)
async def list_dependencies(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[WorkflowDependency]:
    """List all dependencies for a workflow."""
    result = await db.execute(
        select(WorkflowDependency)
        .where(WorkflowDependency.workflow_id == workflow_id)
        .order_by(WorkflowDependency.created_at)
    )
    return list(result.scalars().all())


@router.delete(
    "/{workflow_id}/dependencies/{dependency_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_dependency(
    workflow_id: int,
    dependency_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> None:
    """Remove a workflow dependency."""
    result = await db.execute(
        select(WorkflowDependency).where(
            WorkflowDependency.id == dependency_id,
            WorkflowDependency.workflow_id == workflow_id,
        )
    )
    dep = result.scalar_one_or_none()
    if not dep:
        raise HTTPException(status_code=404, detail="Dependency not found")
    await db.delete(dep)
