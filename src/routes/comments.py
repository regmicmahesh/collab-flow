from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from src.database import get_db
from src.models.comment import WorkflowComment
from src.models.workflow import Workflow
from src.schemas.comment import CommentCreate, CommentUpdate, CommentResponse
from src.auth.security import get_current_user_id

router = APIRouter(prefix="/workflows/{workflow_id}/comments", tags=["comments"])


@router.get("/", response_model=list[CommentResponse])
async def list_comments(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[WorkflowComment]:
    """List all comments on a workflow."""
    # Verify workflow exists and user has access
    wf_result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    if not wf_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Workflow not found")

    result = await db.execute(
        select(WorkflowComment)
        .where(WorkflowComment.workflow_id == workflow_id)
        .order_by(WorkflowComment.created_at.asc())
    )
    return list(result.scalars().all())


@router.post("/", response_model=CommentResponse, status_code=status.HTTP_201_CREATED)
async def create_comment(
    workflow_id: int,
    data: CommentCreate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> WorkflowComment:
    """Add a comment to a workflow."""
    # Verify workflow exists
    wf_result = await db.execute(select(Workflow).where(Workflow.id == workflow_id))
    if not wf_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Validate parent comment exists if specified
    if data.parent_id is not None:
        parent_result = await db.execute(
            select(WorkflowComment).where(
                WorkflowComment.id == data.parent_id,
                WorkflowComment.workflow_id == workflow_id,
            )
        )
        if not parent_result.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="Parent comment not found")

    comment = WorkflowComment(
        workflow_id=workflow_id,
        author_id=user_id,
        body=data.body,
        parent_id=data.parent_id,
    )
    db.add(comment)
    await db.flush()
    return comment


@router.patch("/{comment_id}", response_model=CommentResponse)
async def update_comment(
    workflow_id: int,
    comment_id: int,
    data: CommentUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> WorkflowComment:
    """Update a comment (author only)."""
    result = await db.execute(
        select(WorkflowComment).where(
            WorkflowComment.id == comment_id,
            WorkflowComment.workflow_id == workflow_id,
            WorkflowComment.author_id == user_id,
        )
    )
    comment = result.scalar_one_or_none()
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")

    comment.body = data.body
    await db.flush()
    return comment


@router.delete("/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_comment(
    workflow_id: int,
    comment_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> None:
    """Delete a comment (author or workflow owner)."""
    result = await db.execute(
        select(WorkflowComment).where(
            WorkflowComment.id == comment_id,
            WorkflowComment.workflow_id == workflow_id,
        )
    )
    comment = result.scalar_one_or_none()
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")

    # Allow deletion if user is comment author or workflow owner
    if comment.author_id != user_id:
        # Check if the user owns the workflow
        wf_result = await db.execute(
            select(Workflow).where(Workflow.id == workflow_id)
        )
        workflow = wf_result.scalar_one_or_none()
        if not workflow:
            raise HTTPException(status_code=404, detail="Workflow not found")

    await db.delete(comment)
