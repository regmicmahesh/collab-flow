"""Workflow variable management endpoints.

Provides CRUD operations for workflow-scoped variables and secrets.
Variables can be referenced by workflow steps during execution.

Ticket: CF-392
"""

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.security import get_current_user_id
from src.database import get_db
from src.models.variable import WorkflowVariable
from src.models.workflow import Workflow
from src.schemas.variable import VariableCreate, VariableResponse, VariableUpdate

logger = structlog.get_logger()

router = APIRouter(prefix="/workflows/{workflow_id}/variables", tags=["variables"])


async def _get_owned_workflow(
    workflow_id: int, user_id: int, db: AsyncSession
) -> Workflow:
    """Fetch a workflow and verify ownership."""
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow


@router.get("/", response_model=list[VariableResponse])
async def list_variables(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[WorkflowVariable]:
    """List all variables for a workflow.

    Returns the full variable list including values so that the UI can
    populate edit forms.
    """
    await _get_owned_workflow(workflow_id, user_id, db)
    result = await db.execute(
        select(WorkflowVariable)
        .where(WorkflowVariable.workflow_id == workflow_id)
        .order_by(WorkflowVariable.name)
    )
    return list(result.scalars().all())


@router.post("/", response_model=VariableResponse, status_code=status.HTTP_201_CREATED)
async def create_variable(
    workflow_id: int,
    data: VariableCreate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> WorkflowVariable:
    """Create a new variable for a workflow.

    Variable names must be unique within a workflow.
    """
    await _get_owned_workflow(workflow_id, user_id, db)

    # Check for duplicate name
    existing = await db.execute(
        select(WorkflowVariable).where(
            WorkflowVariable.workflow_id == workflow_id,
            WorkflowVariable.name == data.name,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Variable with this name already exists")

    variable = WorkflowVariable(
        workflow_id=workflow_id,
        name=data.name,
        value=data.value,
        is_secret=data.is_secret,
        description=data.description,
    )
    db.add(variable)
    await db.flush()

    await logger.ainfo(
        "variable_created",
        workflow_id=workflow_id,
        variable_name=data.name,
        is_secret=data.is_secret,
    )
    return variable


@router.get("/{variable_id}", response_model=VariableResponse)
async def get_variable(
    workflow_id: int,
    variable_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> WorkflowVariable:
    """Get a specific variable by ID."""
    await _get_owned_workflow(workflow_id, user_id, db)
    result = await db.execute(
        select(WorkflowVariable).where(
            WorkflowVariable.id == variable_id,
            WorkflowVariable.workflow_id == workflow_id,
        )
    )
    variable = result.scalar_one_or_none()
    if not variable:
        raise HTTPException(status_code=404, detail="Variable not found")
    return variable


@router.patch("/{variable_id}", response_model=VariableResponse)
async def update_variable(
    workflow_id: int,
    variable_id: int,
    data: VariableUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> WorkflowVariable:
    """Update an existing variable's value or description."""
    await _get_owned_workflow(workflow_id, user_id, db)
    result = await db.execute(
        select(WorkflowVariable).where(
            WorkflowVariable.id == variable_id,
            WorkflowVariable.workflow_id == workflow_id,
        )
    )
    variable = result.scalar_one_or_none()
    if not variable:
        raise HTTPException(status_code=404, detail="Variable not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(variable, field, value)

    await db.flush()

    await logger.ainfo(
        "variable_updated",
        workflow_id=workflow_id,
        variable_id=variable_id,
    )
    return variable


@router.delete("/{variable_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_variable(
    workflow_id: int,
    variable_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> None:
    """Delete a variable from a workflow."""
    await _get_owned_workflow(workflow_id, user_id, db)
    result = await db.execute(
        select(WorkflowVariable).where(
            WorkflowVariable.id == variable_id,
            WorkflowVariable.workflow_id == workflow_id,
        )
    )
    variable = result.scalar_one_or_none()
    if not variable:
        raise HTTPException(status_code=404, detail="Variable not found")
    await db.delete(variable)

    await logger.ainfo(
        "variable_deleted",
        workflow_id=workflow_id,
        variable_id=variable_id,
    )