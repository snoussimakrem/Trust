import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class BehavioralEventCreate(BaseModel):
    session_id: str
    element_focused: str
    duration_ms: int


class BehavioralEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    triggered_action: Optional[str] = None


class RankingFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_id: uuid.UUID
    product_rank_score: float
    seller_reliability_score: float
    buyer_trust_score: float
    compared_to_peers_percentile: int
    created_at: datetime
