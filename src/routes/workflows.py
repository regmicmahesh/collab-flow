from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from src.database import get_db
from src.models.workflow import Workflow, WorkflowStep
from src.schemas.workflow import WorkflowCreate, WorkflowResponse, WorkflowUpdate, WorkflowLabelUpdate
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


@router.get("/filter/by-label", response_model=list[WorkflowResponse])
async def filter_workflows_by_label(
    priority_label: str = Query(..., description="Filter by priority label"),
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[Workflow]:
    """Filter workflows by priority label for the current user."""
    result = await db.execute(
        select(Workflow)
        .where(Workflow.owner_id == user_id, Workflow.priority_label == priority_label)
        .order_by(Workflow.created_at.desc())
    )
    return list(result.scalars().all())


@router.patch("/{workflow_id}/label", response_model=WorkflowResponse)
async def update_workflow_label(
    workflow_id: int,
    data: WorkflowLabelUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> Workflow:
    """Update the priority label on a workflow."""
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    workflow.priority_label = data.priority_label
    await db.flush()
    return workflow
