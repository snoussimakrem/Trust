import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_buyer
from app.models.order import Order, OrderStatus
from app.models.user import User
from app.models.verification_image import VerificationImage
from app.schemas.verification import VerificationResponse, VerifyDeliveryRequest
from app.services import ai_service, verification_service

router = APIRouter(prefix="/api/ai", tags=["ai"])


class ProposeSolutionRequest(BaseModel):
    order_id: uuid.UUID
    complaint_description: str


class AnalyzeDeliveryRequest(VerifyDeliveryRequest):
    order_id: uuid.UUID


@router.post("/analyze-delivery", response_model=VerificationResponse)
def analyze_delivery(
    payload: AnalyzeDeliveryRequest,
    buyer: User = Depends(require_buyer),
    db: Session = Depends(get_db),
):
    """JSON-body variant of POST /api/orders/{order_id}/verify for clients
    that upload the image separately (e.g. direct-to-S3 presigned upload)
    and only need to hand the resulting URL to the AI engine."""
    order = db.query(Order).filter(Order.id == payload.order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    if order.buyer_id != buyer.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your order")
    if order.status != OrderStatus.HANDED_OFF:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order must be in 'handed_off' status to verify (currently '{order.status.value}')",
        )
    return verification_service.verify_delivery_photo(db, order, payload.image_url, payload.captured_at)


@router.post("/propose-solution")
def propose_solution(payload: ProposeSolutionRequest, db: Session = Depends(get_db)):
    """Raw negotiation-bot preview call — returns a proposal without opening
    a DisputeResolution record. Use POST /api/orders/{id}/dispute-ai to
    actually file the dispute and notify the seller."""
    order = db.query(Order).filter(Order.id == payload.order_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    latest = (
        db.query(VerificationImage)
        .filter(VerificationImage.order_id == order.id, VerificationImage.ai_analysis_result.isnot(None))
        .order_by(VerificationImage.captured_at.desc())
        .first()
    )
    match_percentage = latest.ai_analysis_result.get("match_percentage") if latest and latest.ai_analysis_result else None
    discrepancy_notes = latest.ai_analysis_result.get("discrepancy_notes", []) if latest and latest.ai_analysis_result else []

    return ai_service.propose_dispute_solution(
        complaint_description=payload.complaint_description,
        discrepancy_notes=discrepancy_notes,
        match_percentage=match_percentage,
    )
