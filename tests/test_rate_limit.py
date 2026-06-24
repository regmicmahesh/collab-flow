import time
from src.middleware.rate_limit import LoginRateLimiter, MAX_ATTEMPTS


def test_allows_initial_attempt():
    """First login attempt should always be allowed."""
    limiter = LoginRateLimiter()
    allowed, _ = limiter.check_rate_limit("user@example.com")
    assert allowed is True


def test_locks_after_max_attempts():
    """Account should be locked after MAX_ATTEMPTS failures."""
    limiter = LoginRateLimiter()
    email = "user@example.com"
    for _ in range(MAX_ATTEMPTS):
        limiter.record_failure(email)

    allowed, retry_after = limiter.check_rate_limit(email)
    assert allowed is False
    assert retry_after > 0


def test_resets_on_success():
    """Successful login should clear the failure counter."""
    limiter = LoginRateLimiter()
    email = "user@example.com"
    for _ in range(MAX_ATTEMPTS - 1):
        limiter.record_failure(email)

    limiter.record_success(email)
    allowed, _ = limiter.check_rate_limit(email)
    assert allowed is True


def test_different_accounts_independent():
    """Rate limiting should be independent per account."""
    limiter = LoginRateLimiter()
    for _ in range(MAX_ATTEMPTS):
        limiter.record_failure("locked@example.com")

    allowed, _ = limiter.check_rate_limit("other@example.com")
    assert allowed is True
