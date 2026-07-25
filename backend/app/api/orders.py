import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.idempotency import IdempotencyGuard, get_idempotency_key
from app.core.security import get_current_user, require_buyer, require_delivery, require_seller
from app.models.order import Order, OrderStatus
from app.models.user import User
from app.schemas.dispute import DisputeAcceptRequest, DisputeCreateRequest, DisputeOut
from app.schemas.order import OrderCancelRequest, OrderCreate, OrderDetail, OrderOut, OrderStatusUpdate
from app.models.verification_image import VerificationImage
from app.schemas.qr_code import QRCodeOut
from app.schemas.verification import VerificationImageOut, VerificationResponse
from app.services import dispute_service, payment_service, qr_service, storage_service, verification_service
from app.services.notification_service import notify_user

router = APIRouter(prefix="/api/orders", tags=["orders"])

payment_idempotency = IdempotencyGuard(scope="order_create_payment")


def _get_order_or_404(db: Session, order_id: uuid.UUID) -> Order:
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


def _assert_participant(order: Order, user: User) -> None:
    participant_ids = {order.buyer_id, order.seller_id, order.delivery_agent_id}
    if user.role != "admin" and user.id not in participant_ids:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a participant on this order")


@router.post("/create", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def create_order_and_pay(
    payload: OrderCreate,
    idempotency_key: str | None = Depends(get_idempotency_key),
    buyer: User = Depends(require_buyer),
    db: Session = Depends(get_db),
):
    """Flow A. Creates the order and immediately captures payment into
    escrow. Idempotency-Key required so a client retry (flaky network after
    the first charge actually succeeded) can never double-charge the buyer."""

    if idempotency_key:
        cached = payment_idempotency.reserve(idempotency_key)
        if cached is not None:
            return cached

    try:
        order = Order(
            buyer_id=buyer.id,
            seller_id=payload.seller_id,
            product_title=payload.product_title,
            product_description=payload.product_description,
            product_price=payload.product_price,
            listing_images=payload.listing_images,
            shipping_address=payload.shipping_address,
            delivery_deadline=payload.delivery_deadline,
            status=OrderStatus.PENDING_PAYMENT,
        )
        db.add(order)
        db.flush()

        payment_service.create_escrow_payment_intent(db, order, buyer, idempotency_key=idempotency_key)
        db.flush()
        db.refresh(order)
    except Exception:
        if idempotency_key:
            payment_idempotency.release(idempotency_key)
        raise

    notify_user(
        str(order.seller_id),
        "new_order_paid",
        {"order_id": str(order.id), "product_title": order.product_title, "amount": str(order.product_price)},
    )

    response = OrderOut.model_validate(order).model_dump(mode="json")
    if idempotency_key:
        payment_idempotency.store_result(idempotency_key, response)
    return response


@router.get("", response_model=list[OrderOut])
def list_my_orders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    query = db.query(Order)
    if current_user.role == "buyer":
        query = query.filter(Order.buyer_id == current_user.id)
    elif current_user.role == "seller":
        query = query.filter(Order.seller_id == current_user.id)
    elif current_user.role == "delivery":
        # Own active deliveries, plus unclaimed shipments available to pick up.
        query = query.filter(
            (Order.delivery_agent_id == current_user.id)
            | ((Order.delivery_agent_id.is_(None)) & (Order.status == OrderStatus.SHIPPED))
        )
    return query.order_by(Order.created_at.desc()).all()


@router.get("/{order_id}", response_model=OrderDetail)
def get_order(order_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = _get_order_or_404(db, order_id)
    _assert_participant(order, current_user)
    return order


@router.put("/{order_id}", response_model=OrderOut)
def update_order(
    order_id: uuid.UUID,
    payload: OrderCreate,
    buyer: User = Depends(require_buyer),
    db: Session = Depends(get_db),
):
    order = _get_order_or_404(db, order_id)
    if order.buyer_id != buyer.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your order")
    if order.status != OrderStatus.DRAFT:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only draft orders can be edited")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(order, field, value)
    db.flush()
    db.refresh(order)
    return order


@router.patch("/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: uuid.UUID,
    payload: OrderCancelRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = _get_order_or_404(db, order_id)
    _assert_participant(order, current_user)

    if order.status in (OrderStatus.COMPLETED_RELEASED, OrderStatus.CANCELLED):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Cannot cancel order in status '{order.status.value}'")

    if order.transaction and order.status not in (OrderStatus.DRAFT, OrderStatus.PENDING_PAYMENT):
        payment_service.refund_escrow(db, order, reason=payload.reason or "buyer_cancelled")
    else:
        order.status = OrderStatus.CANCELLED

    db.flush()
    db.refresh(order)
    return order


@router.patch("/{order_id}/ship", response_model=OrderOut)
def mark_shipped(
    order_id: uuid.UUID, seller: User = Depends(require_seller), db: Session = Depends(get_db)
):
    """Seller confirms the package has left their hands. Only valid once
    payment is safely in escrow — sellers should never ship on spec."""
    order = _get_order_or_404(db, order_id)
    if order.seller_id != seller.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your order")
    if order.status != OrderStatus.PAID_ESCROW:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order must be 'paid_escrow' to ship (currently '{order.status.value}')",
        )
    order.status = OrderStatus.SHIPPED
    db.flush()
    db.refresh(order)

    notify_user(str(order.buyer_id), "order_shipped", {"order_id": str(order.id)})
    return order


@router.patch("/{order_id}/out-for-delivery", response_model=OrderOut)
def mark_out_for_delivery(
    order_id: uuid.UUID, agent: User = Depends(require_delivery), db: Session = Depends(get_db)
):
    """Delivery agent confirms pickup and start of the final leg."""
    order = _get_order_or_404(db, order_id)
    if order.status != OrderStatus.SHIPPED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order must be 'shipped' to start delivery (currently '{order.status.value}')",
        )
    order.delivery_agent_id = order.delivery_agent_id or agent.id
    order.status = OrderStatus.OUT_FOR_DELIVERY
    db.flush()
    db.refresh(order)

    notify_user(str(order.buyer_id), "order_out_for_delivery", {"order_id": str(order.id)})
    return order


@router.get("/{order_id}/qr", response_model=QRCodeOut)
def get_order_qr(order_id: uuid.UUID, buyer: User = Depends(require_buyer), db: Session = Depends(get_db)):
    """Flow B. Rotating handoff QR — poll this every ~55s to keep the buyer's screen fresh."""
    order = _get_order_or_404(db, order_id)
    if order.buyer_id != buyer.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your order")
    return qr_service.generate_current_qr(db, order)


@router.post("/{order_id}/verify", response_model=VerificationResponse)
async def verify_delivery(
    order_id: uuid.UUID,
    image: UploadFile = File(...),
    buyer: User = Depends(require_buyer),
    db: Session = Depends(get_db),
):
    """Flow C. Buyer uploads the unboxing photo; triggers AI visual verification."""
    order = _get_order_or_404(db, order_id)
    if order.buyer_id != buyer.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your order")
    if order.status != OrderStatus.HANDED_OFF:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order must be in 'handed_off' status to verify (currently '{order.status.value}')",
        )

    image_url = await storage_service.upload_image(image, folder=f"verification/{order.id}")
    result = verification_service.verify_delivery_photo(db, order, image_url)
    return result


@router.get("/{order_id}/verification-result", response_model=VerificationImageOut)
def get_latest_verification_result(
    order_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Lets the AI Result screen fetch state on its own (e.g. after a deep
    link or app relaunch) instead of only ever receiving it as a nav param
    from the verify-photo call that just ran."""
    order = _get_order_or_404(db, order_id)
    _assert_participant(order, current_user)

    latest = (
        db.query(VerificationImage)
        .filter(VerificationImage.order_id == order_id)
        .order_by(VerificationImage.captured_at.desc())
        .first()
    )
    if not latest:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No verification recorded for this order yet")
    return latest


@router.post("/{order_id}/dispute-ai", response_model=DisputeOut, status_code=status.HTTP_201_CREATED)
def open_dispute(
    order_id: uuid.UUID,
    payload: DisputeCreateRequest,
    buyer: User = Depends(require_buyer),
    db: Session = Depends(get_db),
):
    """Flow D. Buyer describes the problem; AI proposes a settlement to the seller."""
    order = _get_order_or_404(db, order_id)
    if order.buyer_id != buyer.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your order")
    return dispute_service.create_dispute(db, order, buyer.id, payload.complaint_description)


@router.put("/{order_id}/dispute/accept-solution", response_model=DisputeOut)
def accept_dispute_solution(
    order_id: uuid.UUID,
    payload: DisputeAcceptRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = _get_order_or_404(db, order_id)
    _assert_participant(order, current_user)

    dispute = next((d for d in order.disputes if d.id == payload.dispute_id), None)
    if not dispute:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found on this order")

    return dispute_service.accept_solution(db, dispute)
