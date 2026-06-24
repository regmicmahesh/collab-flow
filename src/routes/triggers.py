from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.security import get_current_user_id
from src.database import get_db
from src.utils.url_validation import UnsafeWebhookURLError, validate_webhook_url

router = APIRouter(prefix="/triggers", tags=["triggers"])


@router.post("/webhook/{workflow_id}")
async def create_webhook_trigger(
    workflow_id: int,
    url: str,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict[str, int | str]:
    """Create a webhook trigger for a workflow.

    The callback URL is validated to block SSRF: only external HTTPS URLs
    whose host does not resolve to a private or reserved address are accepted.
    """
    try:
        safe_url = validate_webhook_url(url)
    except UnsafeWebhookURLError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return {
        "workflow_id": workflow_id,
        "trigger_type": "webhook",
        "url": safe_url,
    }
