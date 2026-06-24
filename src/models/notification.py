from datetime import datetime
from sqlalchemy import String, Integer, Boolean, ForeignKey, DateTime, func, JSON, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base


class NotificationConfig(Base):
    """Notification configuration for workflow events."""

    __tablename__ = "notification_configs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    workflow_id: Mapped[int] = mapped_column(ForeignKey("workflows.id"), nullable=False)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)  # "webhook" or "email"
    destination: Mapped[str] = mapped_column(String(500), nullable=False)  # URL or email address
    events: Mapped[list] = mapped_column(JSON, default=list)  # e.g. ["completed", "failed"]
    template: Mapped[str] = mapped_column(
        Text,
        default="Workflow '{workflow_name}' {event}: {details}",
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    headers: Mapped[dict] = mapped_column(JSON, default=dict)  # Custom headers for webhooks
    last_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    failure_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
