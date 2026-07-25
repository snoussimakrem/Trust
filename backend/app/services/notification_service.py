"""notification_service — fan-out for push notifications + real-time events.

Two channels, used for different purposes:
  * WebSocket (Socket.IO, via the Redis-backed manager) for anything the app
    should react to *live* while open — handoff confirmed, focus-triggered
    support pop-ups, delivery agent GPS.
  * A queued "push" record, handed to Celery (send_push_notification task)
    for delivery via APNs/FCM so it still reaches the user if their app is
    backgrounded or closed.

Both are best-effort: a notification failure should never roll back the
business transaction that triggered it, so callers fire-and-forget this.
"""

import logging

import socketio

from app.core.config import settings
from app.core.socket_manager import room_for_order, room_for_user

logger = logging.getLogger("verifyescrow.notifications")

# write_only client: lets sync code (FastAPI sync route handlers, Celery
# workers running in a separate process) publish into the same Redis pubsub
# channel the ASGI AsyncServer (app.core.socket_manager.sio) is subscribed
# to, without needing an event loop of its own.
_emitter = socketio.RedisManager(settings.REDIS_URL, write_only=True)


def notify_user(user_id: str, event: str, payload: dict) -> None:
    try:
        _emitter.emit(event, payload, room=room_for_user(user_id))
    except Exception:
        logger.exception("Failed to emit websocket event '%s' to user %s", event, user_id)

    _queue_push_notification(user_id, event, payload)


def notify_order_room(order_id: str, event: str, payload: dict) -> None:
    """Broadcasts to anyone currently viewing this order's live tracking screen."""
    try:
        _emitter.emit(event, payload, room=room_for_order(order_id))
    except Exception:
        logger.exception("Failed to emit websocket event '%s' to order %s", event, order_id)


def _queue_push_notification(user_id: str, event: str, payload: dict) -> None:
    from app.workers.tasks import send_push_notification

    send_push_notification.delay(user_id, event, payload)


def emit_focus_trigger(user_id: str, element_focused: str, session_id: str) -> None:
    """Flow E. Called when BehavioralLog analysis decides an element has
    been focused long enough to warrant proactive help."""

    if element_focused.lower() in {"cancel_button", "cancel"}:
        notify_user(
            user_id,
            "proactive_support_popup",
            {
                "session_id": session_id,
                "trigger": "cancel_button_dwell",
                "message": "Need help cancelling this order? We're here to help.",
            },
        )
    elif element_focused.lower() in {"return_policy", "return_policy_link"}:
        notify_user(
            user_id,
            "faq_bubble",
            {
                "session_id": session_id,
                "trigger": "return_policy_dwell",
                "message": "Curious about returns? Items can be returned within 14 days if the AI verification flags a mismatch.",
            },
        )
