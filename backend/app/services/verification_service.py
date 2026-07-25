"""verification_service — Flow C orchestration: ties ai_service's raw model
call to the VerificationImage record and the escrow release/hold decision."""

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.order import Order, OrderStatus
from app.models.verification_image import VerificationImage, VerificationImageStatus
from app.services import ai_service, payment_service
from app.services.notification_service import notify_user


def verify_delivery_photo(db: Session, order: Order, image_url: str, captured_at=None) -> dict:
    verification = VerificationImage(
        order_id=order.id,
        image_url=image_url,
        captured_at=captured_at or datetime.now(timezone.utc),
        status=VerificationImageStatus.PENDING,
    )
    db.add(verification)
    order.status = OrderStatus.AI_VERIFYING
    db.flush()

    try:
        result = ai_service.analyze_delivery_photo(
            delivered_image_url=image_url,
            listing_images=order.listing_images,
            product_title=order.product_title,
            product_description=order.product_description,
        )
    except Exception:
        verification.status = VerificationImageStatus.FAILED
        db.flush()
        raise

    verification.ai_analysis_result = result.model_dump()
    verification.status = VerificationImageStatus.PROCESSED

    funds_released = False
    if result.match_percentage > settings.AI_MATCH_RELEASE_THRESHOLD:
        payment_service.release_escrow(db, order, order.seller, reason="ai_verification_passed")
        funds_released = True
        notify_user(
            str(order.seller_id),
            "escrow_released",
            {"order_id": str(order.id), "match_percentage": result.match_percentage},
        )
        if order.status == OrderStatus.COMPLETED_RELEASED:
            from app.workers.tasks import schedule_ranking_calculation

            schedule_ranking_calculation(str(order.id))
    else:
        order.status = OrderStatus.AWAITING_DOUBLE_CHECK
        notify_user(
            str(order.buyer_id),
            "verification_below_threshold",
            {
                "order_id": str(order.id),
                "match_percentage": result.match_percentage,
                "discrepancy_notes": result.discrepancy_notes,
                "message": "The AI flagged a mismatch. Review the result and choose how to proceed.",
            },
        )

    db.flush()
    db.refresh(verification)

    return {
        "verification": verification,
        "order_status": order.status.value,
        "funds_released": funds_released,
    }
