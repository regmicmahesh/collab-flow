from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from src.database import get_db
from src.models.template import WorkflowTemplate
from src.models.workflow import Workflow, WorkflowStep
from src.schemas.template import (
    TemplatePublish,
    TemplateResponse,
    TemplateListResponse,
    TemplateUseRequest,
)
from src.schemas.workflow import WorkflowResponse
from src.auth.security import get_current_user_id

router = APIRouter(prefix="/templates", tags=["templates"])


@router.post("/", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
async def publish_template(
    data: TemplatePublish,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> WorkflowTemplate:
    """Publish a workflow as a reusable template."""
    # Verify the user owns the workflow
    result = await db.execute(
        select(Workflow)
        .options(selectinload(Workflow.steps))
        .where(Workflow.id == data.workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Snapshot the workflow config and steps into the template
    steps_snapshot = [
        {
            "name": step.name,
            "step_type": step.step_type,
            "config": step.config,
            "order": step.order,
        }
        for step in sorted(workflow.steps, key=lambda s: s.order)
    ]

    template = WorkflowTemplate(
        name=data.name,
        description=data.description,
        category=data.category,
        author_id=user_id,
        source_workflow_id=workflow.id,
        config=workflow.config,
        steps_config=steps_snapshot,
    )
    db.add(template)
    await db.flush()
    return template


@router.get("/", response_model=list[TemplateListResponse])
async def list_templates(
    category: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[WorkflowTemplate]:
    """List all published templates. Optionally filter by category."""
    query = select(WorkflowTemplate).where(WorkflowTemplate.is_published.is_(True))
    if category:
        query = query.where(WorkflowTemplate.category == category)
    query = query.order_by(WorkflowTemplate.use_count.desc())

    result = await db.execute(query)
    return list(result.scalars().all())


@router.get("/{template_id}", response_model=TemplateResponse)
async def get_template(
    template_id: int,
    db: AsyncSession = Depends(get_db),
) -> WorkflowTemplate:
    """Get a specific template by ID."""
    result = await db.execute(
        select(WorkflowTemplate).where(
            WorkflowTemplate.id == template_id,
            WorkflowTemplate.is_published.is_(True),
        )
    )
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    return template


@router.post("/{template_id}/use", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def use_template(
    template_id: int,
    data: TemplateUseRequest,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> Workflow:
    """Create a new workflow from a template."""
    result = await db.execute(
        select(WorkflowTemplate).where(
            WorkflowTemplate.id == template_id,
            WorkflowTemplate.is_published.is_(True),
        )
    )
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    # Create workflow from template snapshot
    workflow = Workflow(
        name=data.name,
        description=data.description or template.description,
        owner_id=template.author_id,
        config=template.config,
    )
    for step_data in template.steps_config:
        step = WorkflowStep(
            name=step_data["name"],
            step_type=step_data["step_type"],
            config=step_data["config"],
            order=step_data["order"],
        )
        workflow.steps.append(step)

    db.add(workflow)

    # Increment usage counter
    template.use_count += 1

    await db.flush()
    return workflow


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(
    template_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> None:
    """Unpublish/delete a template."""
    result = await db.execute(
        select(WorkflowTemplate).where(WorkflowTemplate.id == template_id)
    )
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    template.is_published = False
    await db.flush()
