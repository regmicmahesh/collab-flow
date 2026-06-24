"""Tests for outbound webhook notification service (CF-389)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from src.services.webhook_notifier import (
    WebhookPayload,
    notify_workflow_status_change,
    send_webhook_notification,
)


class TestWebhookPayload:
    def test_to_dict_contains_required_fields(self) -> None:
        payload = WebhookPayload(
            workflow_id=42,
            workflow_name="Deploy Pipeline",
            event="workflow.completed",
            status="completed",
            execution_id=7,
        )
        d = payload.to_dict()
        assert d["workflow_id"] == 42
        assert d["workflow_name"] == "Deploy Pipeline"
        assert d["event"] == "workflow.completed"
        assert d["status"] == "completed"
        assert d["execution_id"] == 7
        assert "timestamp" in d

    def test_to_dict_defaults(self) -> None:
        payload = WebhookPayload(
            workflow_id=1,
            workflow_name="test",
            event="workflow.failed",
            status="failed",
        )
        d = payload.to_dict()
        assert d["execution_id"] is None
        assert d["details"] == {}


class TestSendWebhookNotification:
    @patch("src.services.webhook_notifier.requests.post")
    def test_successful_delivery(self, mock_post: MagicMock) -> None:
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.status_code = 200
        mock_response.text = '{"received": true}'
        mock_response.headers = {"Content-Type": "application/json"}
        mock_post.return_value = mock_response

        payload = WebhookPayload(
            workflow_id=1,
            workflow_name="test",
            event="workflow.completed",
            status="completed",
        )

        result = send_webhook_notification("https://hooks.example.com/cf", payload)
        assert result is True
        mock_post.assert_called_once()

    @patch("src.services.webhook_notifier.requests.post")
    def test_failed_delivery_returns_false(self, mock_post: MagicMock) -> None:
        mock_response = MagicMock()
        mock_response.ok = False
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"
        mock_response.headers = {}
        mock_post.return_value = mock_response

        payload = WebhookPayload(
            workflow_id=1,
            workflow_name="test",
            event="workflow.failed",
            status="failed",
        )

        result = send_webhook_notification("https://hooks.example.com/cf", payload)
        assert result is False

    @patch("src.services.webhook_notifier.requests.post")
    def test_request_exception_returns_false(self, mock_post: MagicMock) -> None:
        import requests

        mock_post.side_effect = requests.ConnectionError("connection refused")

        payload = WebhookPayload(
            workflow_id=1,
            workflow_name="test",
            event="workflow.completed",
            status="completed",
        )

        result = send_webhook_notification("https://unreachable.example.com/hook", payload)
        assert result is False


class TestNotifyWorkflowStatusChange:
    @pytest.mark.asyncio
    async def test_skips_when_no_webhook_url(self) -> None:
        """Should not send anything when config has no webhook_url."""
        with patch("src.services.webhook_notifier.send_webhook_notification") as mock_send:
            await notify_workflow_status_change(
                workflow_id=1,
                workflow_name="test",
                new_status="completed",
                config={},
            )
        mock_send.assert_not_called()

    @pytest.mark.asyncio
    async def test_skips_non_terminal_status(self) -> None:
        """Should not send for intermediate statuses like 'running'."""
        with patch("src.services.webhook_notifier.send_webhook_notification") as mock_send:
            await notify_workflow_status_change(
                workflow_id=1,
                workflow_name="test",
                new_status="running",
                config={"webhook_url": "https://hooks.example.com/cf"},
            )
        mock_send.assert_not_called()

    @pytest.mark.asyncio
    async def test_sends_on_completed(self) -> None:
        with patch("src.services.webhook_notifier.send_webhook_notification") as mock_send:
            await notify_workflow_status_change(
                workflow_id=42,
                workflow_name="Deploy",
                new_status="completed",
                config={"webhook_url": "https://hooks.example.com/cf"},
            )
        mock_send.assert_called_once()
        call_url = mock_send.call_args[0][0]
        assert call_url == "https://hooks.example.com/cf"

    @pytest.mark.asyncio
    async def test_sends_on_failed(self) -> None:
        with patch("src.services.webhook_notifier.send_webhook_notification") as mock_send:
            await notify_workflow_status_change(
                workflow_id=42,
                workflow_name="Deploy",
                new_status="failed",
                config={"webhook_url": "https://hooks.example.com/cf"},
            )
        mock_send.assert_called_once()
        payload = mock_send.call_args[0][1]
        assert payload.event == "workflow.failed"
