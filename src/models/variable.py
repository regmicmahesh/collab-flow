"""Workflow-level variables and secrets.

Variables allow workflows to reference configuration values and secrets
that can be injected into step configs at execution time.

Ticket: CF-392
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base


class WorkflowVariable(Base):
    """A key-value variable scoped to a single workflow.

    Variables marked as ``is_secret`` are intended for sensitive values
    (API keys, tokens, etc.) and are stored alongside regular variables.
    """

    __tablename__ = "workflow_variables"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    workflow_id: Mapped[int] = mapped_column(
        ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    is_secret: Mapped[bool] = mapped_column(default=False)
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )