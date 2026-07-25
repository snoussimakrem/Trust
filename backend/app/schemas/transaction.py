import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.models.transaction import EscrowStatus


class EscrowTransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_id: uuid.UUID
    total_amount: Decimal
    held_amount: Decimal
    status: EscrowStatus
    stripe_payment_intent_id: Optional[str]
    stripe_connect_transfer_id: Optional[str]
    released_at: Optional[datetime]


class EscrowBalanceOut(BaseModel):
    """Aggregate view for the seller earnings dashboard."""

    funds_secured_in_escrow: Decimal
    funds_released_to_date: Decimal
    pending_orders_count: int


class EscrowReleaseRequest(BaseModel):
    order_id: uuid.UUID
    release_percentage: Decimal = Decimal("100")
    reason: Optional[str] = None
