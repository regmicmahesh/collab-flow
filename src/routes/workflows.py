from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

import structlog

from src.database import get_db
from src.models.user import User
from src.models.workflow import Workflow, WorkflowStep

logger = structlog.get_logger()
from src.schemas.workflow import WorkflowCloneRequest, WorkflowCreate, WorkflowResponse, WorkflowUpdate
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


@router.post("/{workflow_id}/clone", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def clone_workflow(
    workflow_id: int,
    body: WorkflowCloneRequest,
    admin: bool = False,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> Workflow:
    """Clone a workflow to a different user (admin only).

    Used for team onboarding — lets admins copy template workflows
    into new team members' accounts.
    """
    if not admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )

    # Fetch source workflow with steps
    result = await db.execute(
        select(Workflow)
        .options(selectinload(Workflow.steps))
        .where(Workflow.id == workflow_id)
    )
    source = result.scalar_one_or_none()
    if not source:
        raise HTTPException(status_code=404, detail="Source workflow not found")

    # Verify target user exists
    target_result = await db.execute(
        select(User).where(User.id == body.target_user_id, User.is_active.is_(True))
    )
    target_user = target_result.scalar_one_or_none()
    if not target_user:
        raise HTTPException(status_code=404, detail="Target user not found")

    # Create the cloned workflow
    cloned_name = body.new_name or f"{source.name} (Copy)"
    cloned = Workflow(
        name=cloned_name,
        description=source.description,
        owner_id=body.target_user_id,
        config=source.config,
        status="draft",
    )

    # Clone all steps
    for step in sorted(source.steps, key=lambda s: s.order):
        cloned.steps.append(
            WorkflowStep(
                name=step.name,
                step_type=step.step_type,
                config=step.config,
                order=step.order,
            )
        )

    db.add(cloned)
    await db.flush()

    await logger.ainfo(
        "workflow_cloned",
        source_id=source.id,
        cloned_id=cloned.id,
        target_user=body.target_user_id,
        cloned_by=user_id,
    )
    return cloned
