import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_db
from src.models.workflow import Workflow, WorkflowStep
from src.schemas.workflow_import import WorkflowImport, WorkflowImportResponse
from src.auth.security import get_current_user_id

logger = structlog.get_logger()

router = APIRouter(prefix="/workflows", tags=["workflows"])


@router.post("/import", response_model=WorkflowImportResponse, status_code=status.HTTP_201_CREATED)
async def import_workflow(
    data: WorkflowImport,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    """Import a workflow from a JSON definition.

    Accepts a complete workflow definition and creates it in the system.
    This is useful for migrating workflows between environments or
    restoring from backups.
    """
    # Use owner_id from payload if provided, otherwise fall back to current user
    effective_owner = data.owner_id if data.owner_id is not None else user_id

    # Create the workflow
    workflow = Workflow(
        name=data.name,
        description=data.description,
        owner_id=effective_owner,
        status=data.status,
        config=data.config,
    )

    # Add steps
    for step_data in data.steps:
        step = WorkflowStep(
            name=step_data.name,
            step_type=step_data.step_type,
            config=step_data.config,
            order=step_data.order,
        )
        workflow.steps.append(step)

    db.add(workflow)
    await db.flush()

    logger.info(
        "workflow_imported",
        workflow_id=workflow.id,
        name=workflow.name,
        steps_count=len(data.steps),
        owner_id=effective_owner,
    )

    return {
        "id": workflow.id,
        "name": workflow.name,
        "description": workflow.description,
        "status": workflow.status,
        "owner_id": workflow.owner_id,
        "steps_imported": len(data.steps),
        "created_at": workflow.created_at,
    }


@router.post("/import/validate")
async def validate_import(
    data: WorkflowImport,
    _user_id: int = Depends(get_current_user_id),
) -> dict:
    """Validate a workflow import payload without creating it.

    Performs schema validation and returns a summary of what
    would be imported. Useful for dry-run validation before
    actual import.
    """
    warnings = []

    if not data.steps:
        warnings.append("Workflow has no steps defined")

    if data.status not in ("draft", "active", "paused", "archived"):
        warnings.append(f"Unusual workflow status: {data.status}")

    # Check for duplicate step orders
    orders = [s.order for s in data.steps]
    if len(orders) != len(set(orders)):
        warnings.append("Duplicate step order values detected")

    return {
        "valid": True,
        "name": data.name,
        "steps_count": len(data.steps),
        "warnings": warnings,
    }
