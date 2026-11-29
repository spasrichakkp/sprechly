"""Check typed or finished-round sentences for the Tafel (in parallel, never twice)."""

import asyncio
import json
import re
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mira import ExamLevel
from app.repositories import whiteboard as whiteboard_repo
from app.schemas.tafel import LiveCorrection
from app.services.exam.history import stored_exam_level
from app.services.learner.api_keys import learner_openrouter_key
from app.services.tafel.analysis import (
    MAX_SENTENCE_CHARS,
    analyze_learner_turn,
    should_check_learner_turn,
)
from app.services.tafel.notebook import save_learner_correction


def split_for_correction(text: str, limit: int = MAX_SENTENCE_CHARS) -> list[str]:
    """Split a long turn (e.g. a B1 presentation) into whole-sentence chunks of at most `limit`."""
    chunks: list[str] = []
    current = ""
    for sentence in re.split(r"(?<=[.!?])\s+", " ".join(text.split())):
        while len(sentence) > limit:  # one very long sentence: cut at a word boundary
            cut = sentence.rfind(" ", 0, limit)
            cut = cut if cut > 0 else limit
            if current:
                chunks.append(current)
                current = ""
            chunks.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if current and len(current) + 1 + len(sentence) > limit:
            chunks.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        chunks.append(current)
    return [chunk for chunk in chunks if chunk]


async def check_learner_sentences(
    db: AsyncSession,
    *,
    user_id: int,
    scenario_id: str,
    sentences: list[tuple[str, str, dict[str, Any]]],
    spoken: bool = False,
    level: ExamLevel | None = None,
    concurrency: int = 4,
) -> list[dict[str, Any]]:
    """Check learner sentences for the Tafel and save every card (correction or rewrite).

    ``sentences`` holds ``(correction_id, text, extra payload fields)``; ``level``
    is the level they were practised at (default: the learner's current one). A
    sentence whose Tafel card already exists is returned from the database instead
    of being analysed again, so a retried request costs nothing. Results keep input
    order; sentences with nothing to show are left out.
    """
    ids = [correction_id for correction_id, _, _ in sentences]
    stored = {
        row.id: {**json.loads(row.data_json), "id": row.id}
        for row in await whiteboard_repo.items_with_ids(db, user_id, ids)
    }
    pending = [
        (correction_id, text, extra)
        for correction_id, text, extra in sentences
        if correction_id not in stored and should_check_learner_turn(text)
    ]
    api_key = await learner_openrouter_key(db, user_id) if pending else None
    if pending and level is None:
        level = await stored_exam_level(db, user_id)
    # Never hold a transaction open across the model calls: SQLite cannot upgrade a
    # stale read to a write once /turn has committed meanwhile ("database is locked").
    await db.commit()
    limit = asyncio.Semaphore(concurrency)

    async def analyse(text: str) -> LiveCorrection | None:
        async with limit:
            return await analyze_learner_turn(text, api_key, level=level or "B1", spoken=spoken)

    found = await asyncio.gather(*(analyse(text) for _, text, _ in pending))
    results = dict(stored)
    for (correction_id, _, extra), correction in zip(pending, found, strict=True):
        if correction is None:
            continue
        payload = {**correction.model_dump(mode="json"), **extra, "id": correction_id}
        await save_learner_correction(
            db, user_id=user_id, scenario_id=scenario_id, correction=payload
        )
        results[correction_id] = payload
    return [results[correction_id] for correction_id in ids if correction_id in results]


async def check_typed_text(
    db: AsyncSession, user_id: int, text: str, scenario_id: str, tafel_session_id: str | None
) -> list[dict[str, Any]]:
    """Check a typed Einfach Reden message for the Tafel (live calls do this themselves).

    Runs beside /turn, so Mira's reply is never delayed by the correction check.
    """
    batch = uuid.uuid4().hex[:12]
    extra: dict[str, Any] = {"source": "text"}
    if tafel_session_id:
        extra["tafel_session_id"] = tafel_session_id
    return await check_learner_sentences(
        db,
        user_id=user_id,
        scenario_id=scenario_id,
        sentences=[
            (f"learner-correction-text-{batch}-{index}", chunk, extra)
            for index, chunk in enumerate(split_for_correction(text))
        ],
    )
