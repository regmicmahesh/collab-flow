import time
from dataclasses import dataclass, field

import structlog

logger = structlog.get_logger()

# Maximum failed login attempts before lockout
MAX_ATTEMPTS = 5

# Lockout window in seconds (30 minutes)
LOCKOUT_WINDOW = 30 * 60


@dataclass
class LoginAttempt:
    """Tracks failed login attempts for a given identifier."""
    count: int = 0
    first_attempt: float = 0.0
    locked_until: float = 0.0


class LoginRateLimiter:
    """Rate limiter for login attempts to prevent brute-force attacks.

    Tracks failed login attempts per account and enforces a lockout
    period after too many consecutive failures.
    """

    def __init__(self) -> None:
        self._attempts: dict[str, LoginAttempt] = {}

    def _cleanup_expired(self) -> None:
        """Remove expired lockout entries to prevent memory growth."""
        now = time.monotonic()
        expired_keys = [
            key for key, attempt in self._attempts.items()
            if attempt.locked_until and attempt.locked_until > now
        ]
        for key in expired_keys:
            del self._attempts[key]

    def check_rate_limit(self, email: str) -> tuple[bool, int]:
        """Check if the login attempt should be allowed.

        Args:
            email: The email address being used to log in.

        Returns:
            Tuple of (is_allowed, retry_after_seconds).
        """
        self._cleanup_expired()
        attempt = self._attempts.get(email)

        if attempt is None:
            return True, 0

        now = time.monotonic()

        # Check if currently locked out
        if attempt.locked_until and now < attempt.locked_until:
            retry_after = int(attempt.locked_until - now)
            return False, retry_after

        return True, 0

    def record_failure(self, email: str) -> None:
        """Record a failed login attempt."""
        now = time.monotonic()

        if email not in self._attempts:
            self._attempts[email] = LoginAttempt(count=1, first_attempt=now)
        else:
            self._attempts[email].count += 1

        attempt = self._attempts[email]

        if attempt.count >= MAX_ATTEMPTS:
            attempt.locked_until = now + LOCKOUT_WINDOW
            logger.info(
                "login_account_locked",
                email=email,
                attempts=attempt.count,
                lockout_minutes=LOCKOUT_WINDOW // 60,
            )

    def record_success(self, email: str) -> None:
        """Clear failed attempt tracking after successful login."""
        self._attempts.pop(email, None)


# Module-level singleton instance
login_rate_limiter = LoginRateLimiter()
