from datetime import timezone

import pytest

from src.utils.timestamps import utc_now


def test_utc_now_returns_timezone_aware():
    """utc_now() must return a timezone-aware datetime."""
    now = utc_now()
    assert now.tzinfo is not None
    assert now.tzinfo == timezone.utc


def test_utc_now_is_utc():
    """utc_now() should be in UTC, not local time."""
    now = utc_now()
    assert now.utcoffset().total_seconds() == 0
