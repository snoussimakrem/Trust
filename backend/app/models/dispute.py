import enum
import uuid
from typing import Optional

from sqlalchemy import Enum, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class DisputeStatus(str, enum.Enum):
    PENDING = "pending"
    AI_NEGOTIATING = "ai_negotiating"
    RESOLVED = "resolved"


class DisputeResolution(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "dispute_resolutions"

    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("orders.id"), nullable=False, index=True
    )
    initiator_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )

    status: Mapped[DisputeStatus] = mapped_column(
        Enum(DisputeStatus, name="dispute_status"), default=DisputeStatus.PENDING, nullable=False
    )

    # {"suggested_partial_refund": float, "return_required": bool, "replacement_offered": bool}
    proposed_solution: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    final_action: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    order: Mapped["Order"] = relationship("Order", back_populates="disputes")
    initiator: Mapped["User"] = relationship("User", foreign_keys=[initiator_id])

    def __repr__(self) -> str:
        return f"<DisputeResolution order={self.order_id} {self.status.value}>"
