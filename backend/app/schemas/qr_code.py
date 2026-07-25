import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.models.qr_code import QRCodeStatus


class QRCodeOut(BaseModel):
    """Returned to the buyer app; payload is what gets rendered/refreshed
    into the actual QR image client-side (or embedded in qr_image_url)."""

    order_id: uuid.UUID
    payload: str
    qr_image_url: Optional[str] = None
    status: QRCodeStatus
    expires_in_seconds: int
    expiration_timestamp: datetime


class QRScanRequest(BaseModel):
    order_id: uuid.UUID
    scanned_payload: str
    latitude: float
    longitude: float


class QRScanResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    success: bool
    order_id: uuid.UUID
    message: str
    scanned_at: Optional[datetime] = None
