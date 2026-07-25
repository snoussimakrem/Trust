"""dispute_service — Flow D: AI-assisted negotiation and settlement."""

from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.dispute import DisputeResolution, DisputeStatus
from app.models.order import Order, OrderStatus
from app.models.verification_image import VerificationImage
from app.services import ai_service, payment_service
from app.services.notification_service import notify_user


def create_dispute(db: Session, order: Order, initiator_id, complaint_description: str) -> DisputeResolution:
    latest_verification = (
        db.query(VerificationImage)
        .filter(VerificationImage.order_id == order.id)
        .order_by(VerificationImage.captured_at.desc())
        .first()
    )

    match_percentage = None
    discrepancy_notes = []
    if latest_verification and latest_verification.ai_analysis_result:
        match_percentage = latest_verification.ai_analysis_result.get("match_percentage")
        discrepancy_notes = latest_verification.ai_analysis_result.get("discrepancy_notes", [])

    proposal_raw = ai_service.propose_dispute_solution(
        complaint_description=complaint_description,
        discrepancy_notes=discrepancy_notes,
        match_percentage=match_percentage,
    )

    dispute = DisputeResolution(
        order_id=order.id,
        initiator_id=initiator_id,
        status=DisputeStatus.AI_NEGOTIATING,
        proposed_solution=proposal_raw,
    )
    db.add(dispute)
    order.status = OrderStatus.DISPUTED
    db.flush()
    db.refresh(dispute)

    notify_user(
        user_id=str(order.seller_id),
        event="dispute_proposal",
        payload={
            "order_id": str(order.id),
            "dispute_id": str(dispute.id),
            "proposal": proposal_raw,
            "message": "The AI has proposed a settlement for a buyer dispute on your order.",
        },
    )
    return dispute


def accept_solution(db: Session, dispute: DisputeResolution) -> DisputeResolution:
    if dispute.status == DisputeStatus.RESOLVED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Dispute already resolved")

    order = dispute.order
    proposal = dispute.proposed_solution or {}

    refund_pct = proposal.get("suggested_partial_refund")
    if refund_pct:
        payment_service.refund_escrow(
            db, order, refund_percentage=Decimal(str(refund_pct)), reason="dispute_resolution"
        )
        remaining_pct = Decimal("100") - Decimal(str(refund_pct))
        if remaining_pct > 0 and order.seller.stripe_connect_account_id:
            payment_service.release_escrow(
                db, order, order.seller, release_percentage=remaining_pct, reason="dispute_resolution"
            )
        final_action = f"partial_refund_{refund_pct}pct"
    else:
        payment_service.release_escrow(db, order, order.seller, reason="dispute_resolution_release")
        final_action = "released_in_full"

    dispute.status = DisputeStatus.RESOLVED
    dispute.final_action = final_action
    db.flush()
    db.refresh(dispute)

    if order.status == OrderStatus.COMPLETED_RELEASED:
        from app.workers.tasks import schedule_ranking_calculation

        schedule_ranking_calculation(str(order.id))

    for user_id in {str(order.buyer_id), str(order.seller_id)}:
        notify_user(
            user_id,
            "dispute_resolved",
            {"order_id": str(order.id), "dispute_id": str(dispute.id), "final_action": final_action},
        )

    return dispute
