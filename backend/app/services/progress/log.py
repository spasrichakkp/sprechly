"""Recording practice: an own fix sent by the browser (one row per practised fix, its final
outcome wins) and a review-card rating (written with the rating's own commit)."""

import json

from loguru import logger
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import utc_now
from app.models.practice import PracticeEvent, PracticeKind, PracticeOutcome
from app.repositories import practice_events as events_repo
from app.schemas.progress import PracticeResultRequest

# A card rated 3 (Schwer) or better was known.
KNOWN_CARD_QUALITY = 3


async def _update_or_add(db: AsyncSession, user_id: int, data: PracticeResultRequest) -> None:
    event = await events_repo.own_fix(db, user_id, data.id)
    if event is None:
        events_repo.add_event(db, PracticeEvent(
            user_id=user_id, kind=PracticeKind.OWN_FIX, ref=data.id, outcome=data.outcome,
            category=data.category, hints_used=data.hints_used,
        ))
    else:
        event.outcome = data.outcome
        event.hints_used = max(event.hints_used, data.hints_used)
        event.updated_at = utc_now()
    await db.commit()


async def record_own_fix(db: AsyncSession, user_id: int, data: PracticeResultRequest) -> None:
    """Save how a practised fix ended; a later result of the same fix ("accepted") replaces it."""
    try:
        await _update_or_add(db, user_id, data)
    except IntegrityError:
        # The same fix arrived twice at once; the other request inserted it, so update that row.
        await db.rollback()
        logger.info(json.dumps({"event": "practice_result_retry", "user_id": user_id}))
        await _update_or_add(db, user_id, data)


def record_card_review(db: AsyncSession, user_id: int, quality: int) -> None:
    """Note a review-card rating; the caller commits it together with the rating."""
    outcome = PracticeOutcome.CORRECT if quality >= KNOWN_CARD_QUALITY else PracticeOutcome.WRONG
    events_repo.add_event(db, PracticeEvent(
        user_id=user_id, kind=PracticeKind.CARD_REVIEW, outcome=outcome, quality=quality,
    ))
