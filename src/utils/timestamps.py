"""Timestamp utilities for consistent UTC datetime handling."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, func
from sqlalchemy.orm import mapped_column, Mapped


def utc_now() -> datetime:
    """Return the current UTC datetime (timezone-aware).

    Use this instead of ``datetime.utcnow()`` (deprecated in 3.12) or
    ``datetime.now()`` (naive) to ensure all application-level timestamps
    are consistent, timezone-aware UTC values.
    """
    return datetime.now(timezone.utc)


def created_at_column() -> Mapped[datetime]:
    """Standard ``created_at`` column with timezone-aware UTC default.

    Uses ``DateTime(timezone=True)`` so the database stores the offset,
    and ``func.now()`` as the server-side default.
    """
    return mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


def updated_at_column() -> Mapped[datetime]:
    """Standard ``updated_at`` column that auto-updates on modification.

    Uses ``DateTime(timezone=True)`` with both ``server_default`` and
    ``onupdate`` set to ``func.now()``.
    """
    return mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


def optional_datetime_column() -> Mapped[datetime | None]:
    """Nullable timezone-aware datetime column.

    Use for fields like ``started_at`` or ``completed_at`` that are set
    after row creation.
    """
    return mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
