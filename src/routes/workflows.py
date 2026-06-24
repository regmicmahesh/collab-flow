from datetime import datetime, timezone

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.auth.security import get_current_user_id
from src.database import get_db
from src.models.workflow import Workflow, WorkflowStep
from src.schemas.workflow import WorkflowCreate, WorkflowResponse, WorkflowUpdate

logger = structlog.get_logger()

router = APIRouter(prefix="/workflows", tags=["workflows"])


@router.get("/", response_model=list[WorkflowResponse])
async def list_workflows(
    include_archived: bool = Query(False, description="Include archived workflows in the listing"),
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[Workflow]:
    """List all workflows owned by the current user.

    By default, archived workflows are excluded. Pass ``include_archived=true``
    to include them.
    """
    query = select(Workflow).where(Workflow.owner_id == user_id)
    if not include_archived:
        query = query.where(Workflow.archived_at.is_(None))
    result = await db.execute(query.order_by(Workflow.created_at.desc()))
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
    """Soft-delete (archive) a workflow instead of permanently removing it.

    Sets ``archived_at`` to the current UTC timestamp. The workflow will no
    longer appear in default listings but can be restored via the unarchive
    endpoint.
    """
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    workflow.archived_at = datetime.now(timezone.utc)
    await db.flush()
    logger.info("workflow_archived", workflow_id=workflow_id, user_id=user_id)


@router.post("/{workflow_id}/archive", status_code=status.HTTP_200_OK)
async def archive_workflow(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    """Archive a workflow (soft-delete).

    Marks the workflow as archived by setting ``archived_at``. The workflow
    is excluded from default listings but remains in the database for audit
    and restoration purposes.
    """
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    if workflow.archived_at is not None:
        raise HTTPException(status_code=400, detail="Workflow is already archived")

    workflow.archived_at = datetime.now(timezone.utc)
    await db.flush()

    logger.info("workflow_archived", workflow_id=workflow_id, user_id=user_id)
    return {"id": workflow.id, "archived_at": str(workflow.archived_at)}


@router.post("/{workflow_id}/unarchive", status_code=status.HTTP_200_OK)
async def unarchive_workflow(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    """Restore a previously archived workflow.

    Clears the ``archived_at`` timestamp so the workflow appears in default
    listings again.
    """
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    if workflow.archived_at is None:
        raise HTTPException(status_code=400, detail="Workflow is not archived")

    workflow.archived_at = None
    await db.flush()

    logger.info("workflow_unarchived", workflow_id=workflow_id, user_id=user_id)
    return {"id": workflow.id, "restored": True}
