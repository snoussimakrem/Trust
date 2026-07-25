import uuid
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.verification_image import VerificationImageStatus

RecommendedAction = Literal["release_funds", "partial_refund_percentage", "hold_for_double_check"]


class AIAnalysisResult(BaseModel):
    """Strict shape the AI Vision prompt must return. Validated on parse so a
    malformed/hallucinated model response fails loudly instead of silently
    releasing funds on bad data."""

    match_percentage: int = Field(ge=0, le=100)
    discrepancy_notes: List[str] = Field(default_factory=list)
    recommendation: RecommendedAction
    partial_refund_percentage: Optional[int] = Field(default=None, ge=0, le=100)


class VerifyDeliveryRequest(BaseModel):
    image_url: str
    captured_at: Optional[datetime] = None


class VerificationImageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_id: uuid.UUID
    image_url: str
    captured_at: datetime
    ai_analysis_result: Optional[AIAnalysisResult]
    status: VerificationImageStatus


class VerificationResponse(BaseModel):
    verification: VerificationImageOut
    order_status: str
    funds_released: bool
