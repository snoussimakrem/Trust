"""Socket.IO connection lifecycle + room subscription handlers.

Clients authenticate on connect with their JWT access token, then join the
per-user room (so notification_service.notify_user reaches them) and, while
viewing an order's live tracking screen, the per-order room (delivery GPS,
handoff confirmation).
"""

import logging

from app.core.security import decode_token
from app.core.socket_manager import room_for_order, room_for_user, sio

logger = logging.getLogger("verifyescrow.socket")


@sio.event
async def connect(sid, environ, auth):
    token = (auth or {}).get("token")
    if not token:
        raise ConnectionRefusedError("Missing auth token")

    try:
        payload = decode_token(token, expected_type="access")
    except Exception:
        raise ConnectionRefusedError("Invalid or expired token")

    user_id = payload.get("sub")
    await sio.save_session(sid, {"user_id": user_id})
    await sio.enter_room(sid, room_for_user(user_id))
    logger.info("socket connected sid=%s user=%s", sid, user_id)


@sio.event
async def subscribe_order(sid, data):
    order_id = data.get("order_id") if isinstance(data, dict) else None
    if not order_id:
        return
    await sio.enter_room(sid, room_for_order(order_id))


@sio.event
async def unsubscribe_order(sid, data):
    order_id = data.get("order_id") if isinstance(data, dict) else None
    if not order_id:
        return
    await sio.leave_room(sid, room_for_order(order_id))


@sio.event
async def disconnect(sid):
    logger.info("socket disconnected sid=%s", sid)
