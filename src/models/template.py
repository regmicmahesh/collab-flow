from datetime import datetime
from sqlalchemy import String, Integer, Text, ForeignKey, DateTime, Boolean, func, JSON
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base


class WorkflowTemplate(Base):
    """Published workflow template that can be reused by other users."""

    __tablename__ = "workflow_templates"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(50), default="general")
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    source_workflow_id: Mapped[int] = mapped_column(ForeignKey("workflows.id"), nullable=False)
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    steps_config: Mapped[list] = mapped_column(JSON, default=list)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True)
    use_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
