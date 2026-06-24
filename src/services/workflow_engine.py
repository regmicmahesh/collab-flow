import structlog
from src.models.workflow import Workflow, WorkflowStep
from src.services.webhook_notifier import notify_workflow_status_change

logger = structlog.get_logger()


class WorkflowEngine:
    """Executes workflow steps in order."""

    async def execute(self, workflow: Workflow) -> dict:
        """Run all steps in a workflow sequentially."""
        results: list[dict] = []
        for step in sorted(workflow.steps, key=lambda s: s.order):
            result = await self._execute_step(step)
            results.append(result)
            if result.get("status") == "failed":
                await logger.awarning("workflow_step_failed", step=step.name, workflow=workflow.name)
                break

        final_status = "completed" if all(r["status"] == "success" for r in results) else "failed"

        # Fire outbound webhook notification on terminal status
        await notify_workflow_status_change(
            workflow_id=workflow.id,
            workflow_name=workflow.name,
            new_status=final_status,
            config=workflow.config or {},
        )

        return {
            "workflow_id": workflow.id,
            "status": final_status,
            "steps": results,
        }

    async def _execute_step(self, step: WorkflowStep) -> dict:
        """Execute a single workflow step."""
        await logger.ainfo("executing_step", step=step.name, type=step.step_type)
        # Step execution logic would go here
        return {"step": step.name, "status": "success"}
