from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_db
from src.auth.security import get_current_user_id

router = APIRouter(prefix="/triggers", tags=["triggers"])


@router.post("/webhook/{workflow_id}")
async def create_webhook_trigger(
    workflow_id: int,
    url: str,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    """Create a webhook trigger for a workflow.

    BUG: No validation on the URL - allows SSRF attacks.
    This should validate that the URL is an external HTTPS URL,
    not an internal/private IP address.
    """
    # TODO(CF-291): Add URL validation to prevent SSRF
    return {"workflow_id": workflow_id, "trigger_type": "webhook", "url": url}
