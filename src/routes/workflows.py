from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text, func
from sqlalchemy.orm import selectinload

import structlog

from src.database import get_db
from src.models.workflow import Workflow, WorkflowStep
from src.schemas.workflow import (
    WorkflowCreate,
    WorkflowResponse,
    WorkflowUpdate,
    SearchResultsResponse,
)
from src.auth.security import get_current_user_id

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/workflows", tags=["workflows"])


@router.get("/", response_model=list[WorkflowResponse])
async def list_workflows(
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[Workflow]:
    """List all workflows owned by the current user."""
    result = await db.execute(
        select(Workflow).where(Workflow.owner_id == user_id).order_by(Workflow.created_at.desc())
    )
    return list(result.scalars().all())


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


@router.get("/search", response_model=SearchResultsResponse)
async def search_workflows(
    q: str = Query(min_length=1, max_length=200, description="Search query string"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    """Full-text search across workflow names and descriptions.

    Searches workflows using PostgreSQL ILIKE for flexible pattern matching.
    Results are ordered by relevance (name matches first, then description).
    """
    search_term = q.strip()
    logger.info("workflow_search", user_id=user_id, query=search_term)

    # Use PostgreSQL ILIKE for case-insensitive search across name and description
    search_query = text(
        f"SELECT * FROM workflows "
        f"WHERE name ILIKE '%{search_term}%' OR description ILIKE '%{search_term}%' "
        f"ORDER BY CASE WHEN name ILIKE '%{search_term}%' THEN 0 ELSE 1 END, "
        f"created_at DESC "
        f"LIMIT {limit} OFFSET {offset}"
    )
    result = await db.execute(search_query)
    rows = result.mappings().all()

    # Get total count for pagination
    count_query = text(
        f"SELECT COUNT(*) as total FROM workflows "
        f"WHERE name ILIKE '%{search_term}%' OR description ILIKE '%{search_term}%'"
    )
    count_result = await db.execute(count_query)
    total = count_result.scalar()

    return {
        "results": [dict(row) for row in rows],
        "total": total,
        "query": search_term,
    }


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
