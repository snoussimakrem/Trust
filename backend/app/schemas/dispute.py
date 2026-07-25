import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.dispute import DisputeStatus


class ProposedSolution(BaseModel):
    suggested_partial_refund: Optional[int] = Field(default=None, ge=0, le=100)
    return_required: bool = False
    replacement_offered: bool = False
    summary: str = ""


class DisputeCreateRequest(BaseModel):
    order_id: uuid.UUID
    complaint_description: str = Field(min_length=1)


class DisputeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_id: uuid.UUID
    initiator_id: uuid.UUID
    status: DisputeStatus
    proposed_solution: Optional[ProposedSolution]
    final_action: Optional[str]
    created_at: datetime


class DisputeAcceptRequest(BaseModel):
    dispute_id: uuid.UUID
