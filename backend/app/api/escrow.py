from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

import stripe

from app.core.config import settings
from app.core.database import get_db
from app.core.idempotency import IdempotencyGuard, get_idempotency_key
from app.core.security import get_current_user, require_admin, require_seller
from app.models.order import Order
from app.models.user import User
from app.schemas.transaction import EscrowBalanceOut, EscrowReleaseRequest, EscrowTransactionOut
from app.services import payment_service

router = APIRouter(prefix="/api/escrow", tags=["escrow"])

release_idempotency = IdempotencyGuard(scope="escrow_release")


@router.get("/balance", response_model=EscrowBalanceOut)
def get_balance(seller: User = Depends(require_seller), db: Session = Depends(get_db)):
    return payment_service.get_seller_balance(db, seller)


@router.post("/release", response_model=EscrowTransactionOut)
def release_escrow(
    payload: EscrowReleaseRequest,
    idempotency_key: str | None = Depends(get_idempotency_key),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Manual/admin override release — the normal path is the automatic
    release inside verification_service once AI match_percentage clears the
    threshold, or dispute_service on a resolved dispute."""

    if idempotency_key:
        cached = release_idempotency.reserve(idempotency_key)
        if cached is not None:
            return cached

    order = db.query(Order).filter(Order.id == payload.order_id).first()
    if not order:
        if idempotency_key:
            release_idempotency.release(idempotency_key)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    try:
        result = payment_service.release_escrow(
            db, order, order.seller, release_percentage=payload.release_percentage, reason=payload.reason
        )
    except Exception:
        if idempotency_key:
            release_idempotency.release(idempotency_key)
        raise

    response = EscrowTransactionOut.model_validate(result).model_dump(mode="json")
    if idempotency_key:
        release_idempotency.store_result(idempotency_key, response)
    return response


@router.post("/webhook", include_in_schema=False)
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    """Reconciles local state against Stripe's authoritative event stream —
    the source of truth for whether money actually moved."""

    payload = await request.body()
    sig_header = request.headers.get("stripe-signature", "")

    try:
        event = stripe.Webhook.construct_event(payload, sig_header, settings.STRIPE_WEBHOOK_SECRET)
    except (ValueError, stripe.error.SignatureVerificationError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid webhook signature")

    if event["type"] == "payment_intent.succeeded":
        intent = event["data"]["object"]
        order_id = intent.get("metadata", {}).get("order_id")
        if order_id:
            order = db.query(Order).filter(Order.id == order_id).first()
            if order:
                payment_service.confirm_escrow_payment(db, order)

    return {"received": True}
