import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.behavioral_log import BehavioralLog
from app.models.ranking import RankingFile
from app.models.user import User
from app.schemas.analytics import BehavioralEventCreate, BehavioralEventOut, RankingFileOut
from app.services.notification_service import emit_focus_trigger

router = APIRouter(prefix="/api/analytics", tags=["analytics"])

FOCUS_TRIGGER_THRESHOLD_MS = 5000


def _record_focus_event(
    payload: BehavioralEventCreate, current_user: User, db: Session
) -> BehavioralEventOut:
    log = BehavioralLog(
        user_id=current_user.id,
        session_id=payload.session_id,
        element_focused=payload.element_focused,
        duration_ms=payload.duration_ms,
    )
    db.add(log)
    db.flush()
    db.refresh(log)

    triggered_action = None
    if payload.duration_ms >= FOCUS_TRIGGER_THRESHOLD_MS:
        emit_focus_trigger(str(current_user.id), payload.element_focused, payload.session_id)
        triggered_action = payload.element_focused

    return BehavioralEventOut(id=log.id, triggered_action=triggered_action)


@router.post("/scroll-focus", response_model=BehavioralEventOut, status_code=status.HTTP_201_CREATED)
def scroll_focus(
    payload: BehavioralEventCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Flow E. If an element has been in-focus for >=5s (e.g. the Cancel
    button, the Return Policy link), proactively surface support."""
    return _record_focus_event(payload, current_user, db)


@router.post("/focus", response_model=BehavioralEventOut, status_code=status.HTTP_201_CREATED)
def focus_alias(
    payload: BehavioralEventCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Alias of /scroll-focus matching the exhaustive endpoint list."""
    return _record_focus_event(payload, current_user, db)


@router.get("/ranking/{order_id}", response_model=RankingFileOut)
def get_ranking(order_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Flow F. Health Score for a completed order, computed 24h after
    completion by the calculate_ranking Celery task."""
    ranking = db.query(RankingFile).filter(RankingFile.order_id == order_id).first()
    if not ranking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ranking not yet available for this order (computed 24h after completion)",
        )
    return ranking
