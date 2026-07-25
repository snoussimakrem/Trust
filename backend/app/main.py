import logging

import socketio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, ai_verification, analytics, auth, delivery, escrow, orders, qr
from app.core.config import settings
from app.core.socket_manager import sio

# Registers the connect/disconnect/subscribe_order handlers onto `sio`.
from app.core import socket_events  # noqa: F401

logging.basicConfig(level=logging.INFO)

fastapi_app = FastAPI(
    title="VerifyEscrow API",
    description="Escrow marketplace backend: payments, QR handoff, AI delivery verification, disputes, ranking.",
    version="1.0.0",
)

fastapi_app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

fastapi_app.include_router(auth.router)
fastapi_app.include_router(orders.router)
fastapi_app.include_router(delivery.router)
fastapi_app.include_router(qr.router)
fastapi_app.include_router(ai_verification.router)
fastapi_app.include_router(escrow.router)
fastapi_app.include_router(analytics.router)
fastapi_app.include_router(admin.router)


@fastapi_app.get("/health", tags=["meta"])
def health():
    return {"status": "ok", "environment": settings.ENVIRONMENT}


# Wraps the FastAPI app so both REST (`/api/...`) and the Socket.IO
# handshake (`/socket.io/...`) are served from the same ASGI entrypoint —
# this is what `uvicorn app.main:app` actually points at.
app = socketio.ASGIApp(sio, other_asgi_app=fastapi_app, socketio_path="socket.io")
