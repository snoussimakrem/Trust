"""Shared Socket.IO server instance. Mounted onto the FastAPI ASGI app in
main.py; imported by services/workers that need to push real-time events
(delivery agent GPS pings, handoff confirmations, focus-triggered chat
pop-ups) without importing the whole app module (avoids circular imports).
"""

import socketio

from app.core.config import settings

# Redis-backed manager: lets sync code (FastAPI request handlers using the
# sync ORM session, and Celery workers in a separate process) publish events
# that this AsyncServer instance picks up and forwards to connected clients,
# without needing those callers to run inside the ASGI event loop themselves.
_redis_manager = socketio.AsyncRedisManager(settings.REDIS_URL)

sio = socketio.AsyncServer(
    async_mode="asgi", client_manager=_redis_manager, cors_allowed_origins="*"
)


def room_for_user(user_id: str) -> str:
    return f"user:{user_id}"


def room_for_order(order_id: str) -> str:
    return f"order:{order_id}"
