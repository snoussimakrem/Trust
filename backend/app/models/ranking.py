import uuid

from sqlalchemy import Float, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class RankingFile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """The Transaction Health Score. Computed by the calculate_ranking Celery
    task 24h after order completion; broadcast to the buyer as a summary of
    how this transaction compared to its peers."""

    __tablename__ = "ranking_files"

    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("orders.id"), unique=True, nullable=False, index=True
    )

    product_rank_score: Mapped[float] = mapped_column(Float, nullable=False)
    seller_reliability_score: Mapped[float] = mapped_column(Float, nullable=False)
    buyer_trust_score: Mapped[float] = mapped_column(Float, nullable=False)
    compared_to_peers_percentile: Mapped[int] = mapped_column(Integer, nullable=False)

    order: Mapped["Order"] = relationship("Order", back_populates="ranking_file")

    def __repr__(self) -> str:
        return f"<RankingFile order={self.order_id} percentile={self.compared_to_peers_percentile}>"
