"""payment_service — the escrow 'Black Box'.

Design: we use Stripe Connect's *separate charges and transfers* pattern
rather than destination charges. The buyer's payment is captured straight
into the PLATFORM's Stripe balance (no `transfer_data` on the PaymentIntent),
so the money is provably sitting with us — not "in transit" to the seller —
for the entire time the order is in `paid_escrow`/`shipped`/etc. Only when
the AI verification (or a resolved dispute) authorizes release do we create
an explicit `stripe.Transfer` to the seller's connected account. That single
Transfer call is the one and only moment funds leave the platform, which is
what makes this auditable as an escrow rather than a pass-through.

Every state-changing function here:
  1. Talks to Stripe first (source of truth for money movement).
  2. Persists the local EscrowTransaction/Order mirror of that state.
  3. Never assumes success — Stripe errors are caught and surfaced as 4xx/5xx
     rather than silently leaving the local DB out of sync with Stripe.
"""

import logging
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

import stripe
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.order import Order, OrderStatus
from app.models.transaction import EscrowStatus, EscrowTransaction
from app.models.user import User

logger = logging.getLogger("verifyescrow.payment")
stripe.api_key = settings.STRIPE_SECRET_KEY

CENTS = Decimal("0.01")


def _to_cents(amount: Decimal) -> int:
    return int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))


def _from_cents(cents: int) -> Decimal:
    return (Decimal(cents) / 100).quantize(CENTS)


def platform_fee_for(amount: Decimal) -> Decimal:
    fee_rate = Decimal(str(settings.PLATFORM_FEE_PERCENT)) / Decimal("100")
    return (amount * fee_rate).quantize(CENTS)


def create_escrow_payment_intent(
    db: Session, order: Order, buyer: User, idempotency_key: Optional[str] = None
) -> EscrowTransaction:
    """Flow A. Buyer pays; funds are captured to the platform balance and
    held — NOT transferred to the seller. Sets Order.status = paid_escrow."""

    if order.status != OrderStatus.PENDING_PAYMENT and order.status != OrderStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order in status '{order.status.value}' cannot be paid",
        )

    amount_cents = _to_cents(Decimal(str(order.product_price)))

    try:
        intent = stripe.PaymentIntent.create(
            amount=amount_cents,
            currency="usd",
            confirm=False,
            capture_method="automatic",
            metadata={"order_id": str(order.id), "buyer_id": str(buyer.id)},
            # Deliberately no `transfer_data` / `on_behalf_of` — funds land
            # and stay in the platform account until an explicit release.
            idempotency_key=idempotency_key,
        )
    except stripe.error.StripeError as exc:
        logger.exception("Stripe PaymentIntent creation failed for order %s", order.id)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Payment provider error: {exc.user_message or str(exc)}"
        )

    escrow_tx = EscrowTransaction(
        order_id=order.id,
        total_amount=order.product_price,
        held_amount=order.product_price,
        status=EscrowStatus.HELD,
        stripe_payment_intent_id=intent.id,
    )
    db.add(escrow_tx)
    order.status = OrderStatus.PAID_ESCROW
    db.flush()
    db.refresh(escrow_tx)
    return escrow_tx


def confirm_escrow_payment(db: Session, order: Order) -> EscrowTransaction:
    """Called from the Stripe webhook handler once `payment_intent.succeeded`
    fires, to reconcile local state against Stripe's authoritative event."""

    escrow_tx = order.transaction
    if escrow_tx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No escrow transaction for order")

    try:
        intent = stripe.PaymentIntent.retrieve(escrow_tx.stripe_payment_intent_id)
    except stripe.error.StripeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))

    if intent.status != "succeeded":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"PaymentIntent not yet succeeded (status={intent.status})",
        )

    if order.status in (OrderStatus.DRAFT, OrderStatus.PENDING_PAYMENT):
        order.status = OrderStatus.PAID_ESCROW
    db.flush()
    return escrow_tx


def release_escrow(
    db: Session,
    order: Order,
    seller: User,
    release_percentage: Decimal = Decimal("100"),
    reason: Optional[str] = None,
) -> EscrowTransaction:
    """Flow C step 4 / Flow D acceptance. Moves held funds (minus the
    platform fee) out to the seller's Stripe Connect account. Supports
    partial release so dispute settlements (e.g. 80% release / 20% refund)
    reuse the exact same code path as a clean full release."""

    escrow_tx = order.transaction
    if escrow_tx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No escrow transaction for order")

    if escrow_tx.status == EscrowStatus.FULLY_RELEASED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Escrow already fully released")

    if not seller.stripe_connect_account_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Seller has not completed Stripe Connect onboarding",
        )

    if not (Decimal("0") < release_percentage <= Decimal("100")):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="release_percentage must be in (0, 100]")

    held = Decimal(str(escrow_tx.held_amount))
    gross_release_amount = (held * release_percentage / Decimal("100")).quantize(CENTS)
    fee = platform_fee_for(gross_release_amount)
    net_to_seller = gross_release_amount - fee

    try:
        transfer = stripe.Transfer.create(
            amount=_to_cents(net_to_seller),
            currency="usd",
            destination=seller.stripe_connect_account_id,
            source_transaction=None,
            metadata={
                "order_id": str(order.id),
                "reason": reason or "verification_passed",
                "release_percentage": str(release_percentage),
            },
        )
    except stripe.error.StripeError as exc:
        logger.exception("Stripe Transfer failed for order %s", order.id)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))

    remaining_held = held - gross_release_amount
    escrow_tx.held_amount = remaining_held
    escrow_tx.stripe_connect_transfer_id = transfer.id
    escrow_tx.status = (
        EscrowStatus.FULLY_RELEASED if remaining_held <= Decimal("0.00") else EscrowStatus.PARTIALLY_RELEASED
    )
    from datetime import datetime, timezone

    escrow_tx.released_at = datetime.now(timezone.utc)

    if escrow_tx.status == EscrowStatus.FULLY_RELEASED:
        order.status = OrderStatus.COMPLETED_RELEASED

    db.flush()
    db.refresh(escrow_tx)
    return escrow_tx


def refund_escrow(
    db: Session, order: Order, refund_percentage: Decimal = Decimal("100"), reason: Optional[str] = None
) -> EscrowTransaction:
    """Refunds some or all of the still-held funds back to the buyer
    (dispute resolution: 'Full Refund' / 'Partial Refund of X%')."""

    escrow_tx = order.transaction
    if escrow_tx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No escrow transaction for order")

    if not (Decimal("0") < refund_percentage <= Decimal("100")):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="refund_percentage must be in (0, 100]")

    held = Decimal(str(escrow_tx.held_amount))
    refund_amount = (held * refund_percentage / Decimal("100")).quantize(CENTS)

    try:
        stripe.Refund.create(
            payment_intent=escrow_tx.stripe_payment_intent_id,
            amount=_to_cents(refund_amount),
            metadata={"order_id": str(order.id), "reason": reason or "dispute_resolution"},
        )
    except stripe.error.StripeError as exc:
        logger.exception("Stripe Refund failed for order %s", order.id)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))

    remaining_held = held - refund_amount
    escrow_tx.held_amount = remaining_held
    escrow_tx.status = EscrowStatus.REFUNDED if remaining_held <= Decimal("0.00") else EscrowStatus.PARTIALLY_RELEASED

    if remaining_held <= Decimal("0.00"):
        order.status = OrderStatus.CANCELLED

    db.flush()
    db.refresh(escrow_tx)
    return escrow_tx


def get_seller_balance(db: Session, seller: User) -> dict:
    orders = seller.orders_as_seller
    secured = Decimal("0")
    released = Decimal("0")
    pending_count = 0

    for order in orders:
        tx = order.transaction
        if not tx:
            continue
        held = Decimal(str(tx.held_amount))
        total = Decimal(str(tx.total_amount))
        secured += held
        released += total - held
        if tx.status in (EscrowStatus.HELD, EscrowStatus.PARTIALLY_RELEASED):
            pending_count += 1

    return {
        "funds_secured_in_escrow": secured,
        "funds_released_to_date": released,
        "pending_orders_count": pending_count,
    }
