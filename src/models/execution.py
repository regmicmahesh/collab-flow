from datetime import datetime

from sqlalchemy import String, Integer, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base
from src.utils.timestamps import created_at_column, optional_datetime_column


class WorkflowExecution(Base):
    """Record of a workflow execution."""

    __tablename__ = "workflow_executions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    workflow_id: Mapped[int] = mapped_column(ForeignKey("workflows.id"), nullable=False)
    triggered_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    started_at: Mapped[datetime | None] = optional_datetime_column()
    completed_at: Mapped[datetime | None] = optional_datetime_column()
    created_at: Mapped[datetime] = created_at_column()
