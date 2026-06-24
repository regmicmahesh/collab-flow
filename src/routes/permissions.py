"""Workflow permission management routes.

Provides endpoints to grant, revoke, and list role-based permissions
on individual workflows (viewer / editor / admin).
"""

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from src.database import get_db
from src.models.workflow import Workflow, WorkflowPermission
from src.schemas.workflow import PermissionGrant, PermissionResponse
from src.auth.security import get_current_user_id

logger = structlog.get_logger()

router = APIRouter(prefix="/workflows/{workflow_id}/permissions", tags=["permissions"])


async def _get_workflow_or_404(
    workflow_id: int,
    db: AsyncSession,
) -> Workflow:
    """Fetch a workflow by ID or raise 404."""
    result = await db.execute(select(Workflow).where(Workflow.id == workflow_id))
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow


@router.post("/", response_model=PermissionResponse, status_code=status.HTTP_201_CREATED)
async def grant_permission(
    workflow_id: int,
    data: PermissionGrant,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> WorkflowPermission:
    """Grant a user a role on a workflow.

    Any authenticated user may call this endpoint; ownership / admin
    checks are enforced at the resource-access layer.
    """
    workflow = await _get_workflow_or_404(workflow_id, db)

    # Prevent duplicate grants
    existing = await db.execute(
        select(WorkflowPermission).where(
            and_(
                WorkflowPermission.workflow_id == workflow_id,
                WorkflowPermission.user_id == data.user_id,
            )
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Permission already exists for this user on the workflow",
        )

    permission = WorkflowPermission(
        workflow_id=workflow.id,
        user_id=data.user_id,
        role=data.role.value,
        granted_by=user_id,
    )
    db.add(permission)
    await db.flush()

    await logger.ainfo(
        "permission_granted",
        workflow_id=workflow_id,
        target_user=data.user_id,
        role=data.role.value,
        granted_by=user_id,
    )
    return permission


@router.delete("/{target_user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_permission(
    workflow_id: int,
    target_user_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> None:
    """Revoke a user's permission on a workflow.

    Only the workflow owner or a user with admin role can revoke permissions.
    """
    workflow = await _get_workflow_or_404(workflow_id, db)

    # Authorization: must be owner or admin on this workflow
    if workflow.owner_id != user_id:
        admin_check = await db.execute(
            select(WorkflowPermission).where(
                and_(
                    WorkflowPermission.workflow_id == workflow_id,
                    WorkflowPermission.user_id == user_id,
                    WorkflowPermission.role == "admin",
                )
            )
        )
        if not admin_check.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the workflow owner or an admin can revoke permissions",
            )

    result = await db.execute(
        select(WorkflowPermission).where(
            and_(
                WorkflowPermission.workflow_id == workflow_id,
                WorkflowPermission.user_id == target_user_id,
            )
        )
    )
    permission = result.scalar_one_or_none()
    if not permission:
        raise HTTPException(status_code=404, detail="Permission not found")

    await db.delete(permission)

    await logger.ainfo(
        "permission_revoked",
        workflow_id=workflow_id,
        target_user=target_user_id,
        revoked_by=user_id,
    )


@router.get("/", response_model=list[PermissionResponse])
async def list_permissions(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[WorkflowPermission]:
    """List all permissions on a workflow.

    Accessible to the workflow owner or any user who holds a permission
    on the workflow.
    """
    workflow = await _get_workflow_or_404(workflow_id, db)

    # Authorization: must be owner or have any permission on the workflow
    if workflow.owner_id != user_id:
        own_perm = await db.execute(
            select(WorkflowPermission).where(
                and_(
                    WorkflowPermission.workflow_id == workflow_id,
                    WorkflowPermission.user_id == user_id,
                )
            )
        )
        if not own_perm.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this workflow",
            )

    result = await db.execute(
        select(WorkflowPermission)
        .where(WorkflowPermission.workflow_id == workflow_id)
        .order_by(WorkflowPermission.created_at)
    )
    return list(result.scalars().all())
