import enum
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Enum, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class QRCodeStatus(str, enum.Enum):
    ACTIVE = "active"
    EXPIRED = "expired"
    SCANNED = "scanned"


class QRCode(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tracks the handoff QR for an order. The live rotating secret (changed
    every QR_SECRET_TTL_SECONDS via HMAC) lives in Redis, not here — this row
    is the durable record of the handoff channel: its base secret material,
    last-known image, and terminal state once scanned."""

    __tablename__ = "qr_codes"

    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("orders.id"), unique=True, nullable=False, index=True
    )

    dynamic_secret_key: Mapped[str] = mapped_column(String(255), nullable=False)
    qr_image_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)

    status: Mapped[QRCodeStatus] = mapped_column(
        Enum(QRCodeStatus, name="qr_code_status"), default=QRCodeStatus.ACTIVE, nullable=False
    )

    expiration_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    scanned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    order: Mapped["Order"] = relationship("Order", back_populates="qr_code")

    def __repr__(self) -> str:
        return f"<QRCode order={self.order_id} {self.status.value}>"
