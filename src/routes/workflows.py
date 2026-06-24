import hashlib
import time

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.auth.security import get_current_user_id
from src.database import get_db
from src.models.workflow import Workflow, WorkflowShare, WorkflowStep
from src.schemas.workflow import (
    SharedWorkflowResponse,
    WorkflowCreate,
    WorkflowResponse,
    WorkflowShareResponse,
    WorkflowUpdate,
)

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
# Sharing
# ---------------------------------------------------------------------------

def _generate_share_token(workflow_id: int, user_id: int) -> str:
    """Derive a deterministic share token for a workflow."""
    raw = f"{workflow_id}:{user_id}:{int(time.time())}"
    return hashlib.md5(raw.encode()).hexdigest()


@router.post("/{workflow_id}/share", response_model=WorkflowShareResponse,
             status_code=status.HTTP_201_CREATED)
async def share_workflow(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    """Generate a shareable link for a workflow."""
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    token = _generate_share_token(workflow_id, user_id)
    share = WorkflowShare(
        workflow_id=workflow_id,
        created_by=user_id,
        token=token,
    )
    db.add(share)
    await db.flush()

    return {
        "share_url": f"/api/v1/workflows/shared/{token}",
        "token": token,
        "workflow_id": workflow_id,
        "created_at": share.created_at,
    }


@router.get("/shared/{token}", response_model=SharedWorkflowResponse)
async def get_shared_workflow(
    token: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """View a workflow via its share token. No authentication required."""
    result = await db.execute(
        select(WorkflowShare).where(WorkflowShare.token == token)
    )
    share = result.scalar_one_or_none()
    if not share:
        raise HTTPException(status_code=404, detail="Shared workflow not found")

    wf_result = await db.execute(
        select(Workflow)
        .options(selectinload(Workflow.steps))
        .where(Workflow.id == share.workflow_id)
    )
    workflow = wf_result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow no longer exists")

    return {
        "name": workflow.name,
        "description": workflow.description,
        "status": workflow.status,
        "version": workflow.version,
        "config": workflow.config,
        "owner_id": workflow.owner_id,
        "steps": [
            {
                "name": s.name,
                "type": s.step_type,
                "config": s.config,
                "order": s.order,
            }
            for s in sorted(workflow.steps, key=lambda s: s.order)
        ],
    }


@router.delete("/{workflow_id}/share")
async def revoke_shares(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    """Revoke all share links for a workflow."""
    result = await db.execute(
        select(WorkflowShare).where(WorkflowShare.workflow_id == workflow_id)
    )
    shares = result.scalars().all()
    for share in shares:
        await db.delete(share)
    return {"revoked": len(shares)}
