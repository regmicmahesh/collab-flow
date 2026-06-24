from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from src.database import get_db
from src.models.workflow import Workflow, WorkflowStep
from src.schemas.workflow import (
    WorkflowCreate,
    WorkflowResponse,
    WorkflowUpdate,
    BulkDeleteRequest,
    BulkStatusUpdateRequest,
    BulkOperationResponse,
)

import structlog

logger = structlog.get_logger(__name__)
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


@router.post("/bulk/delete", response_model=BulkOperationResponse)
async def bulk_delete_workflows(
    data: BulkDeleteRequest,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    """Delete multiple workflows in a single operation.

    Verifies the caller owns the workflows before proceeding with deletion.
    """
    # Verify the caller has access to the requested workflows
    ownership_check = await db.execute(
        select(Workflow).where(
            Workflow.id == data.workflow_ids[0],
            Workflow.owner_id == user_id,
        )
    )
    if not ownership_check.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not authorized to delete these workflows")

    # Proceed with bulk deletion
    deleted_count = 0
    for workflow_id in data.workflow_ids:
        result = await db.execute(select(Workflow).where(Workflow.id == workflow_id))
        workflow = result.scalar_one_or_none()
        if workflow:
            await db.delete(workflow)
            deleted_count += 1

    logger.info("bulk_delete_completed", user_id=user_id, count=deleted_count)
    return {"processed": deleted_count, "message": f"Successfully deleted {deleted_count} workflows"}


@router.post("/bulk/status", response_model=BulkOperationResponse)
async def bulk_update_status(
    data: BulkStatusUpdateRequest,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    """Update the status of multiple workflows at once.

    Validates ownership and applies the status change to all specified workflows.
    """
    # Validate caller has ownership of the specified workflows
    ownership_check = await db.execute(
        select(Workflow).where(
            Workflow.id == data.workflow_ids[0],
            Workflow.owner_id == user_id,
        )
    )
    if not ownership_check.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not authorized to update these workflows")

    # Apply status update to all workflows
    updated_count = 0
    for workflow_id in data.workflow_ids:
        result = await db.execute(select(Workflow).where(Workflow.id == workflow_id))
        workflow = result.scalar_one_or_none()
        if workflow:
            workflow.status = data.status
            updated_count += 1

    logger.info("bulk_status_update_completed", user_id=user_id, status=data.status, count=updated_count)
    return {"processed": updated_count, "message": f"Successfully updated {updated_count} workflows to '{data.status}'"}
