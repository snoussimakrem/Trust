"""qr_service — Flow B: dynamic handoff QR + delivery-agent handshake.

The QR payload embeds a TOTP-style code derived from an HMAC-SHA1 of a
per-order secret + the current 60-second time window (RFC 6238-style),
so the code rotates automatically every QR_SECRET_TTL_SECONDS without any
polling/background job. The *currently valid* code is additionally mirrored
into Redis with a matching TTL — that's the value scan-verification checks
against, so even if a client's clock drifts we still validate against the
single value the server considers live for this window.
"""

import base64
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

import pyotp
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.redis_client import redis_client
from app.models.order import Order, OrderStatus
from app.models.qr_code import QRCode, QRCodeStatus

TTL = settings.QR_SECRET_TTL_SECONDS


def _redis_key(order_id: str) -> str:
    return f"qr:active_code:{order_id}"


def _get_or_create_qr_row(db: Session, order: Order) -> QRCode:
    qr = order.qr_code
    if qr is None:
        raw_secret = secrets.token_bytes(20)
        base32_secret = base64.b32encode(raw_secret).decode("utf-8")
        qr = QRCode(
            order_id=order.id,
            dynamic_secret_key=base32_secret,
            status=QRCodeStatus.ACTIVE,
            expiration_timestamp=datetime.now(timezone.utc) + timedelta(seconds=TTL),
        )
        db.add(qr)
        db.flush()
    return qr


def generate_current_qr(db: Session, order: Order) -> dict:
    """Returns the currently-valid rotating payload for this order's QR screen."""

    if order.status not in (OrderStatus.SHIPPED, OrderStatus.OUT_FOR_DELIVERY, OrderStatus.PAID_ESCROW):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"QR handoff is not available while order is '{order.status.value}'",
        )

    qr = _get_or_create_qr_row(db, order)
    if qr.status == QRCodeStatus.SCANNED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This order has already been handed off")

    totp = pyotp.TOTP(qr.dynamic_secret_key, interval=TTL, digits=8)
    code = totp.now()
    payload = f"{order.id}:{code}"

    now = time.time()
    window_start = int(now // TTL) * TTL
    seconds_remaining = TTL - int(now - window_start)
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=seconds_remaining)

    # Mirror the live code in Redis with a matching TTL — this is what
    # scan-verification checks so validation never has to recompute TOTP
    # math or worry about clock skew between processes.
    redis_client.set(_redis_key(str(order.id)), code, ex=max(seconds_remaining, 1))

    qr.status = QRCodeStatus.ACTIVE
    qr.expiration_timestamp = expires_at
    db.flush()

    return {
        "order_id": order.id,
        "payload": payload,
        "qr_image_url": qr.qr_image_url,
        "status": qr.status,
        "expires_in_seconds": seconds_remaining,
        "expiration_timestamp": expires_at,
    }


def verify_and_scan(
    db: Session, order: Order, scanned_payload: str, latitude: float, longitude: float
) -> dict:
    """Flow B handoff. Delivery agent's device submits what it scanned off the
    buyer's screen; we validate it against the live Redis-held code, and only
    on a match do we transition the order and record GPS."""

    qr = order.qr_code
    if qr is None or qr.status == QRCodeStatus.SCANNED:
        return {
            "success": False,
            "order_id": order.id,
            "message": "No active QR handoff session for this order",
            "scanned_at": None,
        }

    try:
        _, submitted_code = scanned_payload.split(":", 1)
    except ValueError:
        return {"success": False, "order_id": order.id, "message": "Malformed QR payload", "scanned_at": None}

    live_code = redis_client.get(_redis_key(str(order.id)))

    if not live_code or not secrets.compare_digest(live_code, submitted_code):
        return {
            "success": False,
            "order_id": order.id,
            "message": "QR code is invalid or has expired — ask the buyer to refresh their screen",
            "scanned_at": None,
        }

    now = datetime.now(timezone.utc)
    qr.status = QRCodeStatus.SCANNED
    qr.scanned_at = now
    order.status = OrderStatus.HANDED_OFF
    # GPS is recorded for audit/dispute evidence, not persisted as its own
    # column here — surfaced via notification_service to ops/analytics.
    redis_client.delete(_redis_key(str(order.id)))
    db.flush()

    from app.services.notification_service import notify_user

    notify_user(
        user_id=str(order.buyer_id),
        event="handoff_confirmed",
        payload={
            "order_id": str(order.id),
            "message": "Your package has been handed off. Please begin the unboxing verification.",
            "delivery_lat": latitude,
            "delivery_lng": longitude,
        },
    )

    return {"success": True, "order_id": order.id, "message": "Handoff confirmed", "scanned_at": now}
