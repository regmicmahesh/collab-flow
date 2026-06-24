from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.security import get_current_user_id
from src.database import get_db
from src.models.execution import WorkflowExecution
from src.models.workflow import Workflow

router = APIRouter(prefix="/executions", tags=["executions"])


@router.post("/workflows/{workflow_id}/run")
async def trigger_execution(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict[str, object]:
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
) -> list[dict[str, object]]:
    """Get execution history for a workflow."""
    result = await db.execute(
        select(WorkflowExecution)
        .where(WorkflowExecution.workflow_id == workflow_id)
        .order_by(WorkflowExecution.created_at.desc())
        .limit(50)
    )
    return [{"id": e.id, "status": e.status, "created_at": str(e.created_at)}
            for e in result.scalars().all()]
