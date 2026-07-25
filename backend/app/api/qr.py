import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_buyer, require_delivery
from app.models.order import Order
from app.models.user import User
from app.schemas.qr_code import QRCodeOut, QRScanRequest, QRScanResult
from app.services import qr_service

router = APIRouter(prefix="/api/qr", tags=["qr"])


@router.get("/{order_id}", response_model=QRCodeOut)
def get_qr(order_id: uuid.UUID, buyer: User = Depends(require_buyer), db: Session = Depends(get_db)):
    """Alias of GET /api/orders/{order_id}/qr for clients that address QR
    resources directly rather than nesting under orders."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    if order.buyer_id != buyer.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your order")
    return qr_service.generate_current_qr(db, order)


@router.post("/scan-handoff", response_model=QRScanResult)
def scan_handoff(
    payload: QRScanRequest, agent: User = Depends(require_delivery), db: Session = Depends(get_db)
):
    """Alias of PUT /api/delivery/scan-qr. See that endpoint for the
    idempotency-guarded canonical implementation used by the delivery app."""
    order = db.query(Order).filter(Order.id == payload.order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    order.delivery_agent_id = order.delivery_agent_id or agent.id
    return qr_service.verify_and_scan(db, order, payload.scanned_payload, payload.latitude, payload.longitude)
