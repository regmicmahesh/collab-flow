from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import structlog

from src.database import get_db
from src.models.schedule import WorkflowSchedule
from src.models.workflow import Workflow
from src.schemas.schedule import ScheduleCreate, ScheduleResponse, ScheduleUpdate
from src.auth.security import get_current_user_id
from src.services.scheduler import validate_cron_expression, calculate_next_run

router = APIRouter(prefix="/schedules", tags=["schedules"])
logger = structlog.get_logger()


@router.post(
    "/workflows/{workflow_id}/schedules",
    response_model=ScheduleResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_schedule(
    workflow_id: int,
    data: ScheduleCreate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> WorkflowSchedule:
    """Create a cron schedule for a workflow.

    The workflow will be automatically executed according to the provided
    cron expression. Requires ownership of the workflow.
    """
    # Verify user owns the workflow
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Validate the cron expression
    if not validate_cron_expression(data.cron_expression):
        raise HTTPException(
            status_code=422,
            detail=f"Invalid cron expression: '{data.cron_expression}'",
        )

    next_run = calculate_next_run(data.cron_expression)

    schedule = WorkflowSchedule(
        workflow_id=workflow_id,
        created_by=user_id,
        cron_expression=data.cron_expression,
        description=data.description,
        timezone=data.timezone,
        is_active=data.is_active,
        next_run_at=next_run,
    )
    db.add(schedule)
    await db.flush()

    await logger.ainfo(
        "schedule_created",
        schedule_id=schedule.id,
        workflow_id=workflow_id,
        cron=data.cron_expression,
    )
    return schedule


@router.get(
    "/workflows/{workflow_id}/schedules",
    response_model=list[ScheduleResponse],
)
async def list_schedules(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[WorkflowSchedule]:
    """List all schedules for a workflow."""
    # Verify ownership
    wf_result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    if not wf_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Workflow not found")

    result = await db.execute(
        select(WorkflowSchedule)
        .where(WorkflowSchedule.workflow_id == workflow_id)
        .order_by(WorkflowSchedule.created_at.desc())
    )
    return list(result.scalars().all())


@router.get("/schedules/{schedule_id}", response_model=ScheduleResponse)
async def get_schedule(
    schedule_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> WorkflowSchedule:
    """Get a specific schedule by ID."""
    result = await db.execute(
        select(WorkflowSchedule).where(
            WorkflowSchedule.id == schedule_id,
            WorkflowSchedule.created_by == user_id,
        )
    )
    schedule = result.scalar_one_or_none()
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return schedule


@router.patch("/schedules/{schedule_id}", response_model=ScheduleResponse)
async def update_schedule(
    schedule_id: int,
    data: ScheduleUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> WorkflowSchedule:
    """Update an existing schedule."""
    result = await db.execute(
        select(WorkflowSchedule).where(
            WorkflowSchedule.id == schedule_id,
            WorkflowSchedule.created_by == user_id,
        )
    )
    schedule = result.scalar_one_or_none()
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")

    update_data = data.model_dump(exclude_unset=True)

    # Re-validate cron if it's being changed
    if "cron_expression" in update_data:
        if not validate_cron_expression(update_data["cron_expression"]):
            raise HTTPException(
                status_code=422,
                detail=f"Invalid cron expression: '{update_data['cron_expression']}'",
            )
        # Recalculate next run time
        schedule.next_run_at = calculate_next_run(update_data["cron_expression"])

    for field, value in update_data.items():
        setattr(schedule, field, value)

    await db.flush()
    return schedule


@router.delete("/schedules/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_schedule(
    schedule_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> None:
    """Delete a workflow schedule."""
    result = await db.execute(
        select(WorkflowSchedule).where(
            WorkflowSchedule.id == schedule_id,
            WorkflowSchedule.created_by == user_id,
        )
    )
    schedule = result.scalar_one_or_none()
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    await db.delete(schedule)
    await logger.ainfo("schedule_deleted", schedule_id=schedule_id)
