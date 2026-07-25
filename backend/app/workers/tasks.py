import logging
from datetime import datetime, timezone

from app.core.database import session_scope
from app.workers.celery_app import celery_app

logger = logging.getLogger("verifyescrow.celery")


@celery_app.task(bind=True, max_retries=3, default_retry_delay=15)
def process_ai_verification_task(self, order_id: str, image_url: str):
    """Background variant of Flow C's AI analysis. The primary path
    (POST /api/orders/{id}/verify) runs this inline for an immediate
    response; this task exists for retries and for any client that prefers
    fire-and-forget upload + poll for a result instead."""
    from app.models.order import Order
    from app.services import verification_service

    try:
        with session_scope() as db:
            order = db.query(Order).filter(Order.id == order_id).one()
            return verification_service.verify_delivery_photo(db, order, image_url)
    except Exception as exc:
        logger.exception("AI verification task failed for order %s", order_id)
        raise self.retry(exc=exc)


@celery_app.task(bind=True, max_retries=5, default_retry_delay=10)
def send_push_notification(self, user_id: str, event: str, payload: dict):
    """Delivers a push notification via APNs/FCM. Provider wiring is a
    thin adapter point — plug in your APNs/FCM credentials here; the
    caching/queueing/retry contract stays the same regardless of provider."""
    try:
        logger.info("push -> user=%s event=%s payload=%s", user_id, event, payload)
        # e.g. apns_client.send(device_token_for(user_id), event, payload)
    except Exception as exc:
        logger.exception("Push notification delivery failed for user %s", user_id)
        raise self.retry(exc=exc)


@celery_app.task
def calculate_ranking(order_id: str):
    """Flow F. Scheduled 24h after an order reaches completed_released
    (see schedule_ranking_calculation below); computes the Transaction
    Health Score and broadcasts it to the buyer."""
    from app.models.order import Order
    from app.services import ranking_service
    from app.services.notification_service import notify_user

    with session_scope() as db:
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            logger.warning("calculate_ranking: order %s no longer exists", order_id)
            return

        ranking = ranking_service.calculate_ranking(db, order_id)

        notify_user(
            str(order.buyer_id),
            "ranking_ready",
            {
                "order_id": str(order.id),
                "product_rank_score": ranking.product_rank_score,
                "seller_reliability_score": ranking.seller_reliability_score,
                "compared_to_peers_percentile": ranking.compared_to_peers_percentile,
            },
        )


def schedule_ranking_calculation(order_id: str, countdown_seconds: int = 60 * 60 * 24):
    """Called by verification_service/dispute_service right after an order
    transitions to completed_released."""
    calculate_ranking.apply_async(args=[order_id], countdown=countdown_seconds)


@celery_app.task
def sweep_orders_due_for_ranking():
    """Beat-scheduled safety net: catches any completed order older than 24h
    that doesn't yet have a RankingFile, in case its apply_async countdown
    was lost (worker restart, broker flush, etc.)."""
    from app.models.order import Order, OrderStatus

    cutoff = datetime.now(timezone.utc).timestamp() - 60 * 60 * 24
    with session_scope() as db:
        candidates = (
            db.query(Order)
            .filter(Order.status == OrderStatus.COMPLETED_RELEASED, Order.ranking_file.is_(None))
            .all()
        )
        for order in candidates:
            if order.updated_at.timestamp() <= cutoff:
                calculate_ranking.delay(str(order.id))


@celery_app.task
def expire_stale_qr_codes():
    """Beat-scheduled (every minute): flips QRCode rows past their
    expiration_timestamp from active -> expired so QR history/audit reads
    reflect reality even though the live secret already vanished from Redis
    via its own TTL."""
    from app.models.qr_code import QRCode, QRCodeStatus

    now = datetime.now(timezone.utc)
    with session_scope() as db:
        stale = (
            db.query(QRCode)
            .filter(QRCode.status == QRCodeStatus.ACTIVE, QRCode.expiration_timestamp < now)
            .all()
        )
        for qr in stale:
            qr.status = QRCodeStatus.EXPIRED
