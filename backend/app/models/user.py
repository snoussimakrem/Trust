import enum
from typing import List, Optional

from sqlalchemy import Boolean, Enum, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class UserRole(str, enum.Enum):
    BUYER = "buyer"
    SELLER = "seller"
    DELIVERY = "delivery"
    ADMIN = "admin"


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole, name="user_role"), nullable=False)

    # Polymorphic per-role identity: trust_score/reputation_rank apply to
    # buyers, sellers and delivery agents alike (0-1000 scale), so every
    # user carries the same fields rather than splitting into subtables.
    trust_score: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    reputation_rank: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Stripe Connect account id, populated for sellers who onboard to receive payouts.
    stripe_connect_account_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    orders_as_buyer: Mapped[List["Order"]] = relationship(
        "Order", foreign_keys="Order.buyer_id", back_populates="buyer"
    )
    orders_as_seller: Mapped[List["Order"]] = relationship(
        "Order", foreign_keys="Order.seller_id", back_populates="seller"
    )
    orders_as_delivery_agent: Mapped[List["Order"]] = relationship(
        "Order", foreign_keys="Order.delivery_agent_id", back_populates="delivery_agent"
    )
    behavioral_logs: Mapped[List["BehavioralLog"]] = relationship(
        "BehavioralLog", back_populates="user"
    )

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role.value})>"
