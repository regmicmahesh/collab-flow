import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from src.services.notification_service import (
    render_notification_template,
    send_webhook_notification,
    DEFAULT_TEMPLATES,
)


class TestRenderNotificationTemplate:
    """Tests for template rendering."""

    def test_basic_template_rendering(self):
        template = "Workflow '{workflow_name}' {event}"
        context = {"workflow_name": "My Flow", "event": "completed"}
        result = render_notification_template(template, context)
        assert result == "Workflow 'My Flow' completed"

    def test_template_with_all_default_fields(self):
        template = DEFAULT_TEMPLATES["completed"]
        context = {
            "workflow_name": "Daily Report",
            "timestamp": "2024-01-15T10:00:00Z",
            "duration": "42",
        }
        result = render_notification_template(template, context)
        assert "Daily Report" in result
        assert "42" in result

    def test_missing_key_fallback(self):
        """Should handle missing template keys gracefully."""
        template = "Hello {name}, your {thing} is ready"
        context = {"name": "Alice"}
        result = render_notification_template(template, context)
        assert "Alice" in result

    def test_empty_context(self):
        template = "Static message with no placeholders"
        result = render_notification_template(template, {})
        assert result == "Static message with no placeholders"


class TestSendWebhookNotification:
    """Tests for webhook delivery."""

    @pytest.mark.anyio
    @patch("src.services.notification_service.httpx.AsyncClient")
    async def test_successful_delivery(self, mock_client_cls):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await send_webhook_notification(
            "https://hooks.example.com/test",
            {"event": "test"},
        )
        assert result is True

    @pytest.mark.anyio
    @patch("src.services.notification_service.httpx.AsyncClient")
    async def test_failed_delivery(self, mock_client_cls):
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await send_webhook_notification(
            "https://hooks.example.com/test",
            {"event": "test"},
        )
        assert result is False

    @pytest.mark.anyio
    @patch("src.services.notification_service.httpx.AsyncClient")
    async def test_custom_headers_included(self, mock_client_cls):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        await send_webhook_notification(
            "https://hooks.example.com/test",
            {"event": "test"},
            headers={"X-Custom": "value"},
        )
        call_kwargs = mock_client.post.call_args
        assert "X-Custom" in call_kwargs.kwargs["headers"]
