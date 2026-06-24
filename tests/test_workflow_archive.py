"""Tests for workflow archive/unarchive functionality."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest


class TestWorkflowArchiveModel:
    """Validate the archived_at column behaviour."""

    def test_archived_at_default_is_none(self) -> None:
        from src.models.workflow import Workflow

        w = Workflow(name="test", owner_id=1)
        assert w.archived_at is None

    def test_archived_at_accepts_datetime(self) -> None:
        from src.models.workflow import Workflow

        now = datetime.now(timezone.utc)
        w = Workflow(name="test", owner_id=1, archived_at=now)
        assert w.archived_at == now


class TestWorkflowResponseSchema:
    """Validate response schema includes archived_at."""

    def test_schema_includes_archived_at_none(self) -> None:
        from src.schemas.workflow import WorkflowResponse

        data = {
            "id": 1,
            "name": "My Workflow",
            "description": "",
            "status": "draft",
            "version": 1,
            "owner_id": 1,
            "archived_at": None,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        resp = WorkflowResponse(**data)
        assert resp.archived_at is None

    def test_schema_includes_archived_at_value(self) -> None:
        from src.schemas.workflow import WorkflowResponse

        now = datetime.now(timezone.utc)
        data = {
            "id": 1,
            "name": "My Workflow",
            "description": "",
            "status": "draft",
            "version": 1,
            "owner_id": 1,
            "archived_at": now,
            "created_at": now,
            "updated_at": now,
        }
        resp = WorkflowResponse(**data)
        assert resp.archived_at == now
