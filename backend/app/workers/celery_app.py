from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "verifyescrow",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_default_retry_delay=30,
)

celery_app.conf.beat_schedule = {
    "expire-stale-qr-codes-every-minute": {
        "task": "app.workers.tasks.expire_stale_qr_codes",
        "schedule": crontab(minute="*"),
    },
    "sweep-completed-orders-for-ranking-every-hour": {
        "task": "app.workers.tasks.sweep_orders_due_for_ranking",
        "schedule": crontab(minute=0),
    },
}
