import enum
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class EscrowStatus(str, enum.Enum):
    HELD = "held"
    PARTIALLY_RELEASED = "partially_released"
    FULLY_RELEASED = "fully_released"
    REFUNDED = "refunded"


class EscrowTransaction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """The 'Black Box'. This row is the single source of truth for where a
    buyer's money physically sits. It never moves funds itself — it records
    the outcome of calls made through payment_service against Stripe Connect,
    so the DB and Stripe's ledger can always be reconciled against each other."""

    __tablename__ = "escrow_transactions"

    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("orders.id"), unique=True, nullable=False, index=True
    )

    total_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    held_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)

    status: Mapped[EscrowStatus] = mapped_column(
        Enum(EscrowStatus, name="escrow_status"), default=EscrowStatus.HELD, nullable=False
    )

    stripe_payment_intent_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    stripe_connect_transfer_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    released_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    order: Mapped["Order"] = relationship("Order", back_populates="transaction")

    def __repr__(self) -> str:
        return f"<EscrowTransaction order={self.order_id} {self.status.value}>"
