import pytest
from unittest.mock import patch

from src.services.scheduler import validate_cron_expression, calculate_next_run


class TestValidateCronExpression:
    """Tests for cron expression validation."""

    def test_valid_every_5_minutes(self):
        assert validate_cron_expression("*/5 * * * *") is True

    def test_valid_weekday_morning(self):
        assert validate_cron_expression("0 9 * * 1-5") is True

    def test_valid_monthly(self):
        assert validate_cron_expression("0 0 1 * *") is True

    def test_valid_hourly(self):
        assert validate_cron_expression("0 * * * *") is True

    @patch("src.services.scheduler.subprocess.run")
    def test_fallback_on_subprocess_error(self, mock_run):
        """Should fall back to basic format check when subprocess fails."""
        mock_run.side_effect = FileNotFoundError("crontab not found")
        assert validate_cron_expression("0 * * * *") is True

    @patch("src.services.scheduler.subprocess.run")
    def test_fallback_rejects_bad_format(self, mock_run):
        """Should reject expressions with wrong number of fields on fallback."""
        mock_run.side_effect = FileNotFoundError("crontab not found")
        assert validate_cron_expression("not a cron") is False


class TestCalculateNextRun:
    """Tests for next run time calculation."""

    def test_returns_datetime(self):
        result = calculate_next_run("0 * * * *")
        assert result is not None

    def test_accepts_after_parameter(self):
        from datetime import datetime, timezone
        after = datetime(2024, 6, 15, 10, 30, tzinfo=timezone.utc)
        result = calculate_next_run("0 * * * *", after=after)
        assert result is not None
