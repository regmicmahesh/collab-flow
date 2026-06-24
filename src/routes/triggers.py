import uuid
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from src.database import get_db
from src.models.workflow import Workflow
from src.auth.security import get_current_user_id
from src.services.webhook_delivery import deliver_webhook
from src.utils.url_validation import validate_webhook_url

router = APIRouter(prefix="/triggers", tags=["triggers"])


@router.post("/webhook/{workflow_id}")
async def create_webhook_trigger(
    workflow_id: int,
    url: str,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    """Create a webhook trigger for a workflow."""
    validate_webhook_url(url)
    return {"workflow_id": workflow_id, "trigger_type": "webhook", "url": url}


@router.post("/webhook/{workflow_id}/deliver")
async def trigger_webhook_delivery(
    workflow_id: int,
    url: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    """Trigger a webhook delivery for a workflow execution.

    Validates the URL and sends the webhook payload asynchronously
    with automatic retry on failure.
    """
    validate_webhook_url(url)

    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    webhook_id = str(uuid.uuid4())
    payload = {
        "event": "workflow.executed",
        "workflow_id": workflow.id,
        "workflow_name": workflow.name,
        "config": workflow.config,
        "triggered_by": user_id,
    }

    background_tasks.add_task(deliver_webhook, webhook_id, url, payload)

    return {
        "webhook_id": webhook_id,
        "status": "queued",
        "url": url,
    }
