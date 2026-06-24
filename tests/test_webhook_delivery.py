import pytest
from src.services.webhook_delivery import _calculate_retry_delay, DeliveryStatus


def test_retry_delay_exponential_backoff():
    """Verify retry delays follow exponential backoff pattern."""
    assert _calculate_retry_delay(0) == 1.0
    assert _calculate_retry_delay(1) == 2.0
    assert _calculate_retry_delay(2) == 4.0
    assert _calculate_retry_delay(3) == 8.0


def test_retry_delay_increases():
    """Verify each subsequent delay is longer than the previous."""
    delays = [_calculate_retry_delay(i) for i in range(10)]
    for i in range(1, len(delays)):
        assert delays[i] > delays[i - 1]


def test_delivery_status_values():
    """Verify delivery status enum values."""
    assert DeliveryStatus.PENDING == "pending"
    assert DeliveryStatus.SUCCESS == "success"
    assert DeliveryStatus.FAILED == "failed"
    assert DeliveryStatus.RETRYING == "retrying"
