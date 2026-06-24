from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from src.database import get_db
from src.models.workflow import Workflow, WorkflowTag
from src.schemas.workflow import TagCreate, TagResponse, WorkflowResponse
from src.auth.security import get_current_user_id

router = APIRouter(prefix="/workflows", tags=["tags"])


@router.post(
    "/{workflow_id}/tags",
    response_model=TagResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_tag(
    workflow_id: int,
    data: TagCreate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> WorkflowTag:
    """Add a tag to a workflow."""
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Check for duplicate tag on this workflow
    existing = await db.execute(
        select(WorkflowTag).where(
            WorkflowTag.workflow_id == workflow_id,
            WorkflowTag.tag == data.tag,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Tag already exists on this workflow")

    tag = WorkflowTag(workflow_id=workflow_id, tag=data.tag)
    db.add(tag)
    await db.flush()
    return tag


@router.get("/{workflow_id}/tags", response_model=list[TagResponse])
async def list_tags(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[WorkflowTag]:
    """List all tags for a workflow."""
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Workflow not found")

    tags_result = await db.execute(
        select(WorkflowTag)
        .where(WorkflowTag.workflow_id == workflow_id)
        .order_by(WorkflowTag.created_at.desc())
    )
    return list(tags_result.scalars().all())


@router.delete(
    "/{workflow_id}/tags/{tag_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_tag(
    workflow_id: int,
    tag_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> None:
    """Remove a tag from a workflow."""
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Workflow not found")

    tag_result = await db.execute(
        select(WorkflowTag).where(
            WorkflowTag.id == tag_id,
            WorkflowTag.workflow_id == workflow_id,
        )
    )
    tag = tag_result.scalar_one_or_none()
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found")
    await db.delete(tag)


@router.get("/by-tag/{tag}", response_model=list[WorkflowResponse])
async def list_workflows_by_tag(
    tag: str,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[Workflow]:
    """List all workflows that have a specific tag."""
    result = await db.execute(
        select(Workflow)
        .join(WorkflowTag, WorkflowTag.workflow_id == Workflow.id)
        .where(WorkflowTag.tag == tag)
        .order_by(Workflow.created_at.desc())
    )
    return list(result.scalars().all())
