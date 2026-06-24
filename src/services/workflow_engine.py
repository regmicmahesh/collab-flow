import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.execution import WorkflowExecution
from src.models.workflow import Workflow, WorkflowDependency, WorkflowStep

logger = structlog.get_logger()


class WorkflowEngine:
    """Executes workflow steps in order, respecting inter-workflow dependencies."""

    async def check_dependencies_met(
        self, workflow_id: int, db: AsyncSession
    ) -> tuple[bool, list[int]]:
        """Check whether all upstream dependencies have completed.

        Returns ``(all_met, pending_ids)`` where *pending_ids* lists the
        upstream workflow IDs that have not yet completed successfully.
        """
        deps_result = await db.execute(
            select(WorkflowDependency.depends_on_id).where(
                WorkflowDependency.workflow_id == workflow_id,
            )
        )
        upstream_ids = list(deps_result.scalars().all())

        if not upstream_ids:
            return True, []

        # Find the latest execution for each upstream workflow
        pending: list[int] = []
        for uid in upstream_ids:
            exec_result = await db.execute(
                select(WorkflowExecution)
                .where(WorkflowExecution.workflow_id == uid)
                .order_by(WorkflowExecution.created_at.desc())
                .limit(1)
            )
            last_exec = exec_result.scalar_one_or_none()
            if not last_exec or last_exec.status != "completed":
                pending.append(uid)

        return len(pending) == 0, pending

    async def execute(self, workflow: Workflow, db: AsyncSession) -> dict:
        """Run all steps in a workflow sequentially.

        Before starting, verifies that every upstream dependency has a
        successful execution.
        """
        deps_met, pending = await self.check_dependencies_met(workflow.id, db)
        if not deps_met:
            await logger.awarning(
                "workflow_dependencies_not_met",
                workflow=workflow.name,
                pending_upstream=pending,
            )
            return {
                "workflow_id": workflow.id,
                "status": "blocked",
                "pending_dependencies": pending,
            }

        results: list[dict] = []
        for step in sorted(workflow.steps, key=lambda s: s.order):
            result = await self._execute_step(step)
            results.append(result)
            if result.get("status") == "failed":
                await logger.awarning("workflow_step_failed", step=step.name, workflow=workflow.name)
                break

        return {
            "workflow_id": workflow.id,
            "status": "completed" if all(r["status"] == "success" for r in results) else "failed",
            "steps": results,
        }

    async def _execute_step(self, step: WorkflowStep) -> dict:
        """Execute a single workflow step."""
        await logger.ainfo("executing_step", step=step.name, type=step.step_type)
        # Step execution logic would go here
        return {"step": step.name, "status": "success"}
