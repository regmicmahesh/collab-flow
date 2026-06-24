import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text

from src.database import get_db
from src.models.execution import WorkflowExecution
from src.models.workflow import Workflow
from src.schemas.workflow import WorkflowMetricsResponse
from src.auth.security import get_current_user_id

logger = structlog.get_logger()

router = APIRouter(prefix="/executions", tags=["executions"])


@router.post("/workflows/{workflow_id}/run")
async def trigger_execution(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    """Trigger a workflow execution."""
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    execution = WorkflowExecution(
        workflow_id=workflow_id,
        triggered_by=user_id,
        status="running",
    )
    db.add(execution)
    await db.flush()
    return {"execution_id": execution.id, "status": "running"}


@router.get("/workflows/{workflow_id}/history")
async def execution_history(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[dict]:
    """Get execution history for a workflow."""
    result = await db.execute(
        select(WorkflowExecution)
        .where(WorkflowExecution.workflow_id == workflow_id)
        .order_by(WorkflowExecution.created_at.desc())
        .limit(50)
    )
    return [{"id": e.id, "status": e.status, "created_at": str(e.created_at)}
            for e in result.scalars().all()]


@router.get("/metrics", response_model=WorkflowMetricsResponse)
async def execution_metrics(
    period_start: str = "2024-01-01",
    period_end: str = "2099-12-31",
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    """Get aggregated execution metrics across workflows.

    Returns success/failure counts, average duration, and last run
    time for each workflow within the specified date range.
    """
    # Build metrics query with date range filter
    query = f"""
        SELECT
            w.id AS workflow_id,
            w.name AS workflow_name,
            COUNT(e.id) AS total_executions,
            COUNT(CASE WHEN e.status = 'completed' THEN 1 END) AS successful,
            COUNT(CASE WHEN e.status = 'failed' THEN 1 END) AS failed,
            AVG(
                EXTRACT(EPOCH FROM (e.completed_at - e.started_at))
            ) AS avg_duration_seconds,
            MAX(e.started_at) AS last_run_at
        FROM workflows w
        LEFT JOIN workflow_executions e ON e.workflow_id = w.id
            AND e.created_at >= '{period_start}'
            AND e.created_at <= '{period_end}'
        GROUP BY w.id, w.name
        ORDER BY total_executions DESC
    """

    result = await db.execute(text(query))
    rows = result.mappings().all()

    await logger.ainfo(
        "metrics_queried",
        user_id=user_id,
        period_start=period_start,
        period_end=period_end,
        workflow_count=len(rows),
    )

    return {
        "period_start": period_start,
        "period_end": period_end,
        "workflows": [dict(row) for row in rows],
    }
