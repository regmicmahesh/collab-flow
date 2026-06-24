"""Workflow engine unit tests."""

import pytest

from src.models.workflow import Workflow, WorkflowStep
from src.services.workflow_engine import WorkflowEngine


def _workflow_with_steps(*orders: int) -> Workflow:
    workflow = Workflow(id=1, name="demo", owner_id=1)
    workflow.steps = [
        WorkflowStep(id=i + 1, workflow_id=1, name=f"s{i}", step_type="noop", config={}, order=o)
        for i, o in enumerate(orders)
    ]
    return workflow


@pytest.mark.asyncio
async def test_execute_runs_steps_in_order() -> None:
    engine = WorkflowEngine()
    result = await engine.execute(_workflow_with_steps(2, 1))
    assert result["status"] == "completed"
    assert [s["step"] for s in result["steps"]] == ["s1", "s0"]  # orders 1 then 2


@pytest.mark.asyncio
async def test_execute_stops_on_failed_step(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = WorkflowEngine()

    async def fail_second(step: WorkflowStep) -> dict[str, object]:
        if step.order == 2:
            return {"step": step.name, "status": "failed"}
        return {"step": step.name, "status": "success"}

    monkeypatch.setattr(engine, "_execute_step", fail_second)
    result = await engine.execute(_workflow_with_steps(1, 2, 3))
    assert result["status"] == "failed"
    assert len(result["steps"]) == 2
