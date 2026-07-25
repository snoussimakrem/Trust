import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.order import OrderStatus
from app.schemas.user import UserPublicProfile


class OrderCreate(BaseModel):
    seller_id: uuid.UUID
    product_title: str = Field(min_length=1, max_length=255)
    product_description: str
    product_price: Decimal = Field(gt=0)
    listing_images: List[str] = Field(default_factory=list)
    shipping_address: str
    delivery_deadline: Optional[datetime] = None


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    buyer_id: uuid.UUID
    seller_id: uuid.UUID
    delivery_agent_id: Optional[uuid.UUID]
    product_title: str
    product_description: str
    product_price: Decimal
    listing_images: List[str]
    status: OrderStatus
    shipping_address: str
    delivery_deadline: Optional[datetime]
    qr_code_id: Optional[uuid.UUID] = None
    transaction_id: Optional[uuid.UUID] = None
    created_at: datetime
    updated_at: datetime


class OrderDetail(OrderOut):
    buyer: Optional[UserPublicProfile] = None
    seller: Optional[UserPublicProfile] = None
    delivery_agent: Optional[UserPublicProfile] = None


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class OrderCancelRequest(BaseModel):
    reason: Optional[str] = None
