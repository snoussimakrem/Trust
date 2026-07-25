from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.idempotency import IdempotencyGuard, get_idempotency_key
from app.core.security import require_delivery
from app.models.order import Order
from app.models.user import User
from app.schemas.qr_code import QRScanRequest, QRScanResult
from app.services import qr_service
from app.services.notification_service import notify_order_room

router = APIRouter(prefix="/api/delivery", tags=["delivery"])

scan_idempotency = IdempotencyGuard(scope="qr_scan")


class LocationPing(BaseModel):
    order_id: str
    latitude: float
    longitude: float


@router.put("/scan-qr", response_model=QRScanResult)
def scan_qr(
    payload: QRScanRequest,
    idempotency_key: str | None = Depends(get_idempotency_key),
    agent: User = Depends(require_delivery),
    db: Session = Depends(get_db),
):
    """Flow B handoff. Delivery agent scans the buyer's rotating QR. GPS is
    required so a handoff can't be confirmed from off-site. Idempotency-Key
    prevents a retried scan from double-triggering the handed_off transition
    and its downstream buyer notification."""

    if idempotency_key:
        cached = scan_idempotency.reserve(idempotency_key)
        if cached is not None:
            return cached

    order = db.query(Order).filter(Order.id == payload.order_id).first()
    if not order:
        if idempotency_key:
            scan_idempotency.release(idempotency_key)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    order.delivery_agent_id = order.delivery_agent_id or agent.id

    try:
        result = qr_service.verify_and_scan(
            db, order, payload.scanned_payload, payload.latitude, payload.longitude
        )
    except Exception:
        if idempotency_key:
            scan_idempotency.release(idempotency_key)
        raise

    if idempotency_key:
        scan_idempotency.store_result(idempotency_key, {**result, "order_id": str(result["order_id"])})
    return result


@router.post("/location-ping", status_code=status.HTTP_202_ACCEPTED)
def location_ping(payload: LocationPing, agent: User = Depends(require_delivery)):
    """Real-time tracking feed. The delivery app calls this every ~5s while
    en route; we fan it straight out over the order's WebSocket room rather
    than persisting a location history row per ping."""
    notify_order_room(
        payload.order_id,
        "delivery_location_update",
        {"agent_id": str(agent.id), "latitude": payload.latitude, "longitude": payload.longitude},
    )
    return {"accepted": True}
