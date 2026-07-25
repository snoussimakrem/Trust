import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin


class BehavioralLog(UUIDPrimaryKeyMixin, Base):
    """Raw engagement events used by the scroll/focus AI to detect friction
    (e.g. dwelling on the Cancel button) and proactively trigger support."""

    __tablename__ = "behavioral_logs"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    session_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    element_focused: Mapped[str] = mapped_column(String(255), nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship("User", back_populates="behavioral_logs")

    def __repr__(self) -> str:
        return f"<BehavioralLog user={self.user_id} {self.element_focused} {self.duration_ms}ms>"
