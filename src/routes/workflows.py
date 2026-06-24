import base64
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from src.database import get_db
from src.models.workflow import Workflow, WorkflowStep
from src.schemas.workflow import (
    PaginatedResponse,
    WorkflowCreate,
    WorkflowResponse,
    WorkflowUpdate,
)
from src.auth.security import get_current_user_id

router = APIRouter(prefix="/workflows", tags=["workflows"])

# ---------------------------------------------------------------------------
# Cursor helpers
# ---------------------------------------------------------------------------

def _encode_cursor(workflow_id: int, created_at: datetime) -> str:
    """Encode a pagination cursor from the last item's id and created_at."""
    raw = f"{workflow_id}:{created_at.isoformat()}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def _decode_cursor(cursor: str) -> tuple[int, datetime]:
    """Decode an opaque cursor back into (workflow_id, created_at).

    Raises ``ValueError`` for malformed cursors so the caller can return
    a 422 to the client.
    """
    try:
        raw = base64.urlsafe_b64decode(cursor.encode()).decode()
        id_str, ts_str = raw.split(":", 1)
        return int(id_str), datetime.fromisoformat(ts_str)
    except Exception as exc:
        raise ValueError(f"Invalid cursor: {cursor}") from exc


@router.get("/", response_model=PaginatedResponse[WorkflowResponse])
async def list_workflows(
    cursor: str | None = Query(default=None, description="Opaque pagination cursor from a previous response."),
    limit: int = Query(default=20, ge=1, le=100, description="Number of items per page (1–100)."),
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> PaginatedResponse[WorkflowResponse]:
    """List workflows owned by the current user with cursor-based pagination.

    Results are ordered by ``created_at`` descending (newest first).  Pass the
    ``next_cursor`` value from a previous response to fetch the next page.
    """
    query = (
        select(Workflow)
        .where(Workflow.owner_id == user_id)
        .order_by(Workflow.created_at.desc(), Workflow.id.desc())
    )

    if cursor is not None:
        try:
            cursor_id, cursor_ts = _decode_cursor(cursor)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Malformed pagination cursor.",
            )
        # Seek past the cursor position (keyset pagination)
        query = query.where(
            (Workflow.created_at < cursor_ts)
            | ((Workflow.created_at == cursor_ts) & (Workflow.id < cursor_id))
        )

    # Fetch one extra row to determine whether more pages exist
    result = await db.execute(query.limit(limit + 1))
    rows = list(result.scalars().all())

    has_more = len(rows) > limit
    items = rows[:limit]

    next_cursor = None
    if has_more and items:
        last = items[-1]
        next_cursor = _encode_cursor(last.id, last.created_at)

    return PaginatedResponse(
        items=[WorkflowResponse.model_validate(w) for w in items],
        next_cursor=next_cursor,
        has_more=has_more,
    )


@router.post("/", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def create_workflow(
    data: WorkflowCreate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> Workflow:
    """Create a new workflow with optional steps."""
    workflow = Workflow(name=data.name, description=data.description, owner_id=user_id, config=data.config)
    for step_data in data.steps:
        step = WorkflowStep(**step_data.model_dump())
        workflow.steps.append(step)
    db.add(workflow)
    await db.flush()
    return workflow


@router.get("/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> Workflow:
    """Get a specific workflow by ID."""
    result = await db.execute(
        select(Workflow)
        .options(selectinload(Workflow.steps))
        .where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow


@router.patch("/{workflow_id}", response_model=WorkflowResponse)
async def update_workflow(
    workflow_id: int,
    data: WorkflowUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> Workflow:
    """Update an existing workflow."""
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(workflow, field, value)

    await db.flush()
    return workflow


@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workflow(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> None:
    """Delete a workflow."""
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    await db.delete(workflow)
