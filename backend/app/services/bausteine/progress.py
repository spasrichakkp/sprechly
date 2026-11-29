"""The learner's bricks: derived mastery, the sets of a level, and reviews.

A brick moves from new to learning to known only through reviews on different days: a correct
answer lengthens the interval only while the brick is due, so repeating it in one sitting
cannot fill it in. A wrong answer always starts the interval again. "Automatic" additionally
needs unprompted speech in live calls (``services.bausteine.voice``).
"""

import json
from datetime import date
from typing import Any

from loguru import logger
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.content.bausteine import CHUNKS, SETS
from app.core.clock import utc_now
from app.core.errors import NotFoundError
from app.core.immutable import thaw
from app.models.bausteine import BrickProgress
from app.repositories import bausteine as bricks_repo
from app.schemas.bausteine import (
    BausteineResponse,
    BrickSetView,
    BrickState,
    ChunkView,
    Mastery,
    ReviewOutcome,
    SentenceView,
)
from app.services.srs.sm2 import sm2_update

KNOWN_INTERVAL_DAYS = 7
AUTOMATIC_USES = 3
AUTOMATIC_SESSIONS = 2
GOAL_LIMIT = 5
_QUALITY = {ReviewOutcome.CORRECT: 4, ReviewOutcome.HELPED: 3, ReviewOutcome.WRONG: 1}


def derive_mastery(progress: BrickProgress | None, uses: int, sessions: int) -> Mastery:
    if progress is None or progress.reviews == 0:
        return Mastery.NEW
    # A lapse sets the interval back to one day, so it reads as learning here too.
    if progress.interval < KNOWN_INTERVAL_DAYS:
        return Mastery.LEARNING
    if uses >= AUTOMATIC_USES and sessions >= AUTOMATIC_SESSIONS:
        return Mastery.AUTOMATIC
    return Mastery.KNOWN


def brick_state(progress: BrickProgress | None, spoken: tuple[int, int], today: date) -> BrickState:
    uses, sessions = spoken
    reviewed = progress is not None and progress.reviews > 0
    return BrickState(
        mastery=derive_mastery(progress, uses, sessions),
        reviews=progress.reviews if progress else 0,
        due=progress.next_review if reviewed else None,
        is_due=reviewed and progress.next_review <= today,
        spoken=uses,
        spoken_sessions=sessions,
    )


def _goal_rank(state: BrickState) -> tuple[int, date]:
    """Due bricks first, then known ones still to be said unprompted, then the rest."""
    if state.mastery == Mastery.AUTOMATIC:
        tier = 4
    elif state.is_due:
        tier = 0
    elif state.mastery == Mastery.KNOWN:
        tier = 1
    elif state.mastery == Mastery.LEARNING:
        tier = 2
    else:
        tier = 3
    return tier, state.due or date.max


def goal_ids(states: dict[str, BrickState]) -> list[str]:
    """At most five chunks for Mira to steer a call towards (ties keep the set's order)."""
    return sorted(states, key=lambda chunk_id: _goal_rank(states[chunk_id]))[:GOAL_LIMIT]


async def bausteine_view(db: AsyncSession, user_id: int, level: str) -> BausteineResponse:
    today = date.today()
    progress = {row.chunk_id: row for row in await bricks_repo.progress_rows(db, user_id)}
    spoken = await bricks_repo.spoken_counts(db, user_id)
    sets = []
    for brick_set in SETS:
        if brick_set["level"] != level:
            continue
        states = {
            chunk["id"]: brick_state(progress.get(chunk["id"]), spoken.get(chunk["id"], (0, 0)), today)
            for chunk in brick_set["chunks"]
        }
        sets.append(BrickSetView(
            id=brick_set["id"], title=brick_set["title"], subtitle=brick_set["subtitle"],
            chunks=[_chunk_view(chunk, states[chunk["id"]]) for chunk in brick_set["chunks"]],
            sentences=[SentenceView.model_validate(thaw(item)) for item in brick_set["sentences"]],
            goals=goal_ids(states),
        ))
    return BausteineResponse(date=today, level=level, goal_limit=GOAL_LIMIT, sets=sets)


def _chunk_view(chunk: Any, state: BrickState) -> ChunkView:
    data = thaw(chunk)
    return ChunkView.model_validate({**data, "usage": data["register"], "state": state})


async def _apply_review(db: AsyncSession, user_id: int, chunk_id: str, outcome: ReviewOutcome) -> BrickProgress:
    today = date.today()
    progress = await bricks_repo.progress_of(db, user_id, chunk_id)
    if progress is None:
        progress = BrickProgress(user_id=user_id, chunk_id=chunk_id, reviews=0, lapses=0,
                                 repetitions=0, interval=0, ease_factor=2.5, next_review=today)
        bricks_repo.add_progress(db, progress)
    wrong = outcome == ReviewOutcome.WRONG
    if not wrong and progress.reviews and progress.next_review > today:
        return progress  # free practice ahead of time: the schedule stays
    if wrong and progress.reviews:
        progress.lapses += 1
    sm2_update(progress, quality=_QUALITY[outcome])
    progress.reviews += 1
    progress.updated_at = utc_now()
    await db.commit()
    return progress


async def review_brick(db: AsyncSession, user_id: int, chunk_id: str, outcome: ReviewOutcome) -> BrickState:
    """Record how a brick's exercise ended and return the brick's new state."""
    if chunk_id not in CHUNKS:
        raise NotFoundError("This brick does not exist.")
    try:
        progress = await _apply_review(db, user_id, chunk_id, outcome)
    except IntegrityError:
        # The same new brick was reviewed twice at once; the other request inserted its row.
        await db.rollback()
        logger.info(json.dumps({"event": "brick_review_retry", "user_id": user_id, "chunk_id": chunk_id}))
        progress = await _apply_review(db, user_id, chunk_id, outcome)
    spoken = await bricks_repo.spoken_counts(db, user_id)
    return brick_state(progress, spoken.get(chunk_id, (0, 0)), date.today())
