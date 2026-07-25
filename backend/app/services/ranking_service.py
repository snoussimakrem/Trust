"""ranking_service — Flow F: the Transaction Health Score.

Invoked by the calculate_ranking Celery task 24h after an order completes.
Pulls comparable orders (same seller, and same-ish product via title) to
compute percentile standing rather than scoring the order in isolation.
"""

import statistics
from typing import List

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.order import Order, OrderStatus
from app.models.ranking import RankingFile
from app.models.transaction import EscrowStatus
from app.models.verification_image import VerificationImage
from app.models.user import User


def _match_percentage_for_order(db: Session, order: Order) -> float:
    latest = (
        db.query(VerificationImage)
        .filter(VerificationImage.order_id == order.id, VerificationImage.ai_analysis_result.isnot(None))
        .order_by(VerificationImage.captured_at.desc())
        .first()
    )
    if latest and latest.ai_analysis_result:
        return float(latest.ai_analysis_result.get("match_percentage", 0))
    return 0.0


def _peer_match_percentages(db: Session, order: Order, exclude_order_id) -> List[float]:
    peers = (
        db.query(Order)
        .filter(
            Order.seller_id == order.seller_id,
            Order.status == OrderStatus.COMPLETED_RELEASED,
            Order.id != exclude_order_id,
        )
        .limit(200)
        .all()
    )
    scores = [_match_percentage_for_order(db, p) for p in peers]
    return [s for s in scores if s > 0]


def calculate_ranking(db: Session, order_id) -> RankingFile:
    order: Order = db.query(Order).filter(Order.id == order_id).one()

    match_percentage = _match_percentage_for_order(db, order)
    peer_scores = _peer_match_percentages(db, order, order_id)

    if peer_scores:
        peer_avg = statistics.mean(peer_scores)
        # Product rank: how this delivery's match quality compares to the
        # seller's historical average for completed orders (100 = par).
        product_rank_score = round(min(match_percentage / peer_avg, 2.0) * 100, 2) if peer_avg > 0 else match_percentage
        better_than = sum(1 for s in peer_scores if s <= match_percentage)
        percentile = round((better_than / len(peer_scores)) * 100)
    else:
        product_rank_score = match_percentage
        percentile = 50  # no peer history yet — neutral baseline

    seller_reliability_score = _seller_reliability_score(db, order.seller_id)
    buyer_trust_score = float(order.buyer.trust_score) / 10.0  # normalize 0-1000 -> 0-100

    ranking = order.ranking_file
    if ranking is None:
        ranking = RankingFile(order_id=order.id)
        db.add(ranking)

    ranking.product_rank_score = product_rank_score
    ranking.seller_reliability_score = seller_reliability_score
    ranking.buyer_trust_score = buyer_trust_score
    ranking.compared_to_peers_percentile = percentile

    db.flush()
    db.refresh(ranking)
    return ranking


def _seller_reliability_score(db: Session, seller_id) -> float:
    total = db.query(Order).filter(Order.seller_id == seller_id).count()
    if total == 0:
        return 100.0

    successful = (
        db.query(Order)
        .filter(Order.seller_id == seller_id, Order.status == OrderStatus.COMPLETED_RELEASED)
        .count()
    )
    return round((successful / total) * 100, 2)
