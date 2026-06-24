"""Execution log viewer endpoints.

Provides read access to structured step-by-step logs produced during
workflow executions, and administrative log cleanup.

Ticket: CF-393
"""

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.security import get_current_user_id
from src.database import get_db
from src.models.execution import WorkflowExecution
from src.models.execution_log import ExecutionLog
from src.schemas.execution_log import ExecutionLogResponse, ExecutionLogSummary

logger = structlog.get_logger()

router = APIRouter(prefix="/executions", tags=["execution-logs"])


@router.get("/{execution_id}/logs", response_model=list[ExecutionLogResponse])
async def get_execution_logs(
    execution_id: int,
    level: str | None = None,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[ExecutionLog]:
    """Get all log entries for a workflow execution.

    Returns step-by-step logs ordered by step execution order,
    including the full step configuration snapshot and output.

    Optionally filter by log level (info, warning, error).
    """
    # Verify the execution exists
    exec_result = await db.execute(
        select(WorkflowExecution).where(WorkflowExecution.id == execution_id)
    )
    execution = exec_result.scalar_one_or_none()
    if not execution:
        raise HTTPException(status_code=404, detail="Execution not found")

    # Build log query
    query = select(ExecutionLog).where(
        ExecutionLog.execution_id == execution_id
    ).order_by(ExecutionLog.step_order, ExecutionLog.created_at)

    if level:
        query = query.where(ExecutionLog.level == level)

    result = await db.execute(query)
    logs = list(result.scalars().all())

    await logger.ainfo(
        "execution_logs_viewed",
        execution_id=execution_id,
        log_count=len(logs),
        user_id=user_id,
    )
    return logs


@router.get("/{execution_id}/logs/summary", response_model=list[ExecutionLogSummary])
async def get_execution_log_summary(
    execution_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[ExecutionLog]:
    """Get a compact summary of execution logs without step configs.

    Useful for overview displays where full configuration details
    aren't needed.
    """
    exec_result = await db.execute(
        select(WorkflowExecution).where(WorkflowExecution.id == execution_id)
    )
    execution = exec_result.scalar_one_or_none()
    if not execution:
        raise HTTPException(status_code=404, detail="Execution not found")

    result = await db.execute(
        select(ExecutionLog)
        .where(ExecutionLog.execution_id == execution_id)
        .order_by(ExecutionLog.step_order)
    )
    return list(result.scalars().all())


@router.get("/{execution_id}/logs/{log_id}", response_model=ExecutionLogResponse)
async def get_execution_log_entry(
    execution_id: int,
    log_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> ExecutionLog:
    """Get a specific log entry by ID.

    Returns the full log entry including step configuration and output
    data for detailed inspection.
    """
    result = await db.execute(
        select(ExecutionLog).where(
            ExecutionLog.id == log_id,
            ExecutionLog.execution_id == execution_id,
        )
    )
    log_entry = result.scalar_one_or_none()
    if not log_entry:
        raise HTTPException(status_code=404, detail="Log entry not found")
    return log_entry


@router.delete("/{execution_id}/logs", status_code=status.HTTP_204_NO_CONTENT)
async def delete_execution_logs(
    execution_id: int,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete all log entries for an execution.

    Used for cleanup of old execution data to manage storage.
    This is an administrative operation for log retention management.
    """
    # Verify execution exists
    exec_result = await db.execute(
        select(WorkflowExecution).where(WorkflowExecution.id == execution_id)
    )
    if not exec_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Execution not found")

    await db.execute(
        delete(ExecutionLog).where(ExecutionLog.execution_id == execution_id)
    )

    await logger.ainfo(
        "execution_logs_deleted",
        execution_id=execution_id,
    )