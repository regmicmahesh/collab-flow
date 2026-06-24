import structlog

from src.models.workflow import Workflow, WorkflowStep

logger = structlog.get_logger()


class WorkflowEngine:
    """Executes workflow steps in order."""

    async def execute(self, workflow: Workflow) -> dict[str, object]:
        """Run all steps in a workflow sequentially."""
        results: list[dict[str, object]] = []
        for step in sorted(workflow.steps, key=lambda s: s.order):
            result = await self._execute_step(step)
            results.append(result)
            if result.get("status") == "failed":
                await logger.awarning(
                    "workflow_step_failed", step=step.name, workflow=workflow.name
                )
                break

        return {
            "workflow_id": workflow.id,
            "status": (
                "completed"
                if all(r.get("status") == "success" for r in results)
                else "failed"
            ),
            "steps": results,
        }

    async def _execute_step(self, step: WorkflowStep) -> dict[str, object]:
        """Execute a single workflow step."""
        await logger.ainfo("executing_step", step=step.name, type=step.step_type)
        # Step execution logic would go here
        return {"step": step.name, "status": "success"}
