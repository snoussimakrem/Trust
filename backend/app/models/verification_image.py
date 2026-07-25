import enum
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Enum, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class VerificationImageStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSED = "processed"
    FAILED = "failed"


class VerificationImage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "verification_images"

    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("orders.id"), nullable=False, index=True
    )

    image_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # {"match_percentage": 0-100, "discrepancy_notes": [...], "recommendation": "..."}
    ai_analysis_result: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)

    status: Mapped[VerificationImageStatus] = mapped_column(
        Enum(VerificationImageStatus, name="verification_image_status"),
        default=VerificationImageStatus.PENDING,
        nullable=False,
    )

    order: Mapped["Order"] = relationship("Order", back_populates="verification_images")

    def __repr__(self) -> str:
        return f"<VerificationImage order={self.order_id} {self.status.value}>"
