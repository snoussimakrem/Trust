import enum
import uuid
from datetime import datetime
from typing import List, Optional

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class OrderStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING_PAYMENT = "pending_payment"
    PAID_ESCROW = "paid_escrow"
    SHIPPED = "shipped"
    OUT_FOR_DELIVERY = "out_for_delivery"
    HANDED_OFF = "handed_off"
    AI_VERIFYING = "ai_verifying"
    AWAITING_DOUBLE_CHECK = "awaiting_double_check"
    COMPLETED_RELEASED = "completed_released"
    CANCELLED = "cancelled"
    DISPUTED = "disputed"


class Order(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "orders"

    buyer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    seller_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    delivery_agent_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True, index=True
    )

    product_title: Mapped[str] = mapped_column(String(255), nullable=False)
    product_description: Mapped[str] = mapped_column(Text, nullable=False)
    product_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    listing_images: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)

    status: Mapped[OrderStatus] = mapped_column(
        Enum(OrderStatus, name="order_status"), default=OrderStatus.DRAFT, nullable=False, index=True
    )

    shipping_address: Mapped[str] = mapped_column(Text, nullable=False)
    delivery_deadline: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    buyer: Mapped["User"] = relationship(
        "User", foreign_keys=[buyer_id], back_populates="orders_as_buyer"
    )
    seller: Mapped["User"] = relationship(
        "User", foreign_keys=[seller_id], back_populates="orders_as_seller"
    )
    delivery_agent: Mapped[Optional["User"]] = relationship(
        "User", foreign_keys=[delivery_agent_id], back_populates="orders_as_delivery_agent"
    )

    # QRCode and EscrowTransaction each hold the FK back to Order (order_id)
    # rather than Order holding qr_code_id/transaction_id directly — that
    # would require a circular FK pair (Order <-> QRCode, Order <-> Transaction)
    # resolved at insert time. A one-to-one child relationship is equivalent
    # and avoids the ALTER-TABLE dance; qr_code_id/transaction_id below are
    # convenience read accessors for API responses.
    qr_code: Mapped[Optional["QRCode"]] = relationship(
        "QRCode", back_populates="order", uselist=False, cascade="all, delete-orphan"
    )
    transaction: Mapped[Optional["EscrowTransaction"]] = relationship(
        "EscrowTransaction", back_populates="order", uselist=False, cascade="all, delete-orphan"
    )
    verification_images: Mapped[List["VerificationImage"]] = relationship(
        "VerificationImage", back_populates="order", cascade="all, delete-orphan"
    )
    disputes: Mapped[List["DisputeResolution"]] = relationship(
        "DisputeResolution", back_populates="order", cascade="all, delete-orphan"
    )
    ranking_file: Mapped[Optional["RankingFile"]] = relationship(
        "RankingFile", back_populates="order", uselist=False, cascade="all, delete-orphan"
    )

    @property
    def qr_code_id(self) -> Optional[uuid.UUID]:
        return self.qr_code.id if self.qr_code else None

    @property
    def transaction_id(self) -> Optional[uuid.UUID]:
        return self.transaction.id if self.transaction else None

    def __repr__(self) -> str:
        return f"<Order {self.id} {self.status.value}>"
