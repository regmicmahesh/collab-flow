"""Workflow version diff endpoint.

Allows users to compare two versions of a workflow and see exactly
what changed in config, steps, and metadata.
"""

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from src.database import get_db
from src.models.workflow import WorkflowVersion
from src.schemas.workflow import WorkflowDiffResponse
from src.services.workflow_diff import compute_version_diff
from src.auth.security import get_current_user_id

logger = structlog.get_logger()

router = APIRouter(prefix="/workflows", tags=["workflows"])


@router.get("/{workflow_id}/diff", response_model=WorkflowDiffResponse)
async def diff_workflow_versions(
    workflow_id: int,
    old: int = Query(..., description="Source version number", ge=1),
    new: int = Query(..., description="Target version number", ge=1),
    db: AsyncSession = Depends(get_db),
    _user_id: int = Depends(get_current_user_id),
) -> dict:
    """Compare two versions of a workflow.

    Returns a structured diff showing changes to metadata fields,
    config keys, and step definitions between the two versions.
    """
    if old == new:
        raise HTTPException(status_code=400, detail="Cannot diff a version against itself")

    if old > new:
        old, new = new, old

    # Fetch both version snapshots
    old_result = await db.execute(
        select(WorkflowVersion).where(
            WorkflowVersion.workflow_id == workflow_id,
            WorkflowVersion.version_number == old,
        )
    )
    old_version = old_result.scalar_one_or_none()
    if not old_version:
        raise HTTPException(status_code=404, detail=f"Version {old} not found")

    new_result = await db.execute(
        select(WorkflowVersion).where(
            WorkflowVersion.workflow_id == workflow_id,
            WorkflowVersion.version_number == new,
        )
    )
    new_version = new_result.scalar_one_or_none()
    if not new_version:
        raise HTTPException(status_code=404, detail=f"Version {new} not found")

    await logger.ainfo(
        "computing_workflow_diff",
        workflow_id=workflow_id,
        old_version=old,
        new_version=new,
    )

    diff = compute_version_diff(
        old_version={
            "version_number": old_version.version_number,
            "name": old_version.name,
            "description": old_version.description,
            "status": old_version.status,
            "config": old_version.config,
            "steps_snapshot": old_version.steps_snapshot,
        },
        new_version={
            "version_number": new_version.version_number,
            "name": new_version.name,
            "description": new_version.description,
            "status": new_version.status,
            "config": new_version.config,
            "steps_snapshot": new_version.steps_snapshot,
        },
    )

    return diff
