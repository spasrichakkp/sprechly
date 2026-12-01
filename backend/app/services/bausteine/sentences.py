"""The learner's sentences as bricks: corrected ones collected from the Tafel, generated ones
and typed ones. Reads are committed before any model call (SQLite holds no lock meanwhile)."""

import asyncio
import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from loguru import logger
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.content.bausteine import SETS
from app.core.clock import utc_now
from app.core.errors import (
    ForbiddenError,
    InvalidInputError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.core.serialization import load_json
from app.models.bausteine import BrickSentence
from app.repositories import brick_sentences as sentences_repo
from app.repositories import whiteboard as whiteboard_repo
from app.schemas.brick_sentences import (
    MAX_SENTENCE_CHARS,
    BrickSentenceList,
    BrickSentenceView,
    Plates,
    ReplySentence,
    SentenceSource,
)
from app.services.bausteine.plates import SplitProblem, build_plates, well_punctuated, words_of
from app.services.bausteine.writer import (
    ask_for_bricks,
    exact_task,
    proofread,
    typed_task,
    writing_task,
)
from app.services.learner.api_keys import learner_openrouter_key

LIST_LIMIT = 30
COLLECT_BATCH = 3
# Corrections this recent are split on their own while the learner watches; older ones on request,
# so that opening the tab never sends a backlog of hundreds to the model.
RECENT = timedelta(hours=3)
ATTEMPTS = 2
AVOID_REPEATS = 20
EXPRESSIONS = 8
# A "correction" that keeps fewer of the typed words than this is another sentence (or a translation).
KEPT_WORDS_SHARE = 0.5

NO_KEY = "Add your OpenRouter key under Einstellungen → Dein Konto first."
UNSPLITTABLE = "This could not be split into bricks. Check that it is German and try again."

_collecting: dict[int, asyncio.Lock] = {}


@dataclass
class _Draft:
    sentence: str
    plates: Plates | None
    original: str | None = None
    said_at: datetime | None = None


def text_key(sentence: str) -> str:
    return hashlib.sha256(" ".join(words_of(sentence)).encode("utf-8")).hexdigest()


def _view(row: BrickSentence) -> BrickSentenceView:
    plates = None
    if row.plates_json:
        try:
            plates = Plates.model_validate_json(row.plates_json)
        except ValidationError:
            logger.warning(json.dumps({"event": "bausteine_stored_plates_invalid", "sentence_id": row.id}))
    return BrickSentenceView(
        id=row.id, source=row.source, sentence=row.sentence, original=row.original,
        said_at=row.said_at.replace(tzinfo=UTC), plates=plates)


async def _api_key(db: AsyncSession, user_id: int) -> str:
    key = await learner_openrouter_key(db, user_id)
    if not key:
        raise ForbiddenError(NO_KEY)
    return key


def _plates_of(sentence: str, reply: ReplySentence) -> tuple[Plates | None, str]:
    try:
        return build_plates(sentence, reply), ""
    except SplitProblem as problem:
        logger.warning(json.dumps({"event": "bausteine_split_rejected", "problem": str(problem)}))
        return None, str(problem)


async def _split_exactly(sentences: list[str], api_key: str, level: str) -> dict[str, Plates]:
    """Plates for sentences whose words are fixed, keyed by ``text_key``; what failed is asked
    once more with the reason."""
    found: dict[str, Plates] = {}
    missing = {text_key(sentence): sentence for sentence in sentences}
    problem = ""
    for _ in range(ATTEMPTS):
        task = exact_task(list(missing.values()))
        if problem:
            task += f"\nYour last reply was rejected: {problem}."
        for reply in await ask_for_bricks(task, api_key, level):
            key = text_key(" ".join(brick.text for brick in reply.bricks))
            if key in missing:
                plates, problem = _plates_of(missing[key], reply)
                if plates:
                    found[key] = plates
                    del missing[key]
        if not missing:
            break
        problem = problem or "the bricks must be exactly each sentence's words, in order"
    return found


async def _store(db: AsyncSession, user_id: int, source: SentenceSource,
                 drafts: Sequence[_Draft]) -> list[BrickSentenceView]:
    """Save drafts; a sentence the learner already has is updated and shown again."""
    saved = []
    for draft in drafts:
        key = text_key(draft.sentence)
        row = (await sentences_repo.sentences_by_keys(db, user_id, [key])).get(key)
        if row is None:
            row = BrickSentence(user_id=user_id, text_key=key)
            sentences_repo.add_sentence(db, row)
        row.source = source.value
        row.sentence = draft.sentence
        row.original = draft.original
        row.plates_json = draft.plates.model_dump_json() if draft.plates else None
        row.hidden = False
        row.said_at = draft.said_at or utc_now()
        try:
            await db.commit()
        except IntegrityError:  # another request saved the same sentence meanwhile
            await db.rollback()
            logger.info(json.dumps({"event": "bausteine_sentence_exists", "user_id": user_id}))
            continue
        saved.append(_view(row))  # now: a later rollback would expire the row
    return saved


# ── Typed and generated sentences ─────────────────────────────────────────


async def add_typed_sentence(db: AsyncSession, user_id: int, level: str, text: str) -> BrickSentenceView:
    typed = " ".join(text.split())
    if len(words_of(typed)) < 2:
        raise InvalidInputError("Type a whole sentence, at least two words.")
    key = text_key(typed)
    stored = (await sentences_repo.sentences_by_keys(db, user_id, [key])).get(key)
    if stored is not None and stored.plates_json:  # already split: no model call
        stored.source, stored.hidden, stored.said_at = SentenceSource.TYPED.value, False, utc_now()
        await db.commit()
        return _view(stored)
    api_key = await _api_key(db, user_id)
    await db.commit()
    draft = await _correct_and_split(typed, api_key, level)
    await proofread([draft.plates], api_key)
    saved = await _store(db, user_id, SentenceSource.TYPED, [draft])
    if not saved:
        raise ServiceUnavailableError("The sentence was not saved. Try again.")
    return saved[0]


async def _correct_and_split(typed: str, api_key: str, level: str) -> _Draft:
    task = typed_task(typed)
    for _ in range(ATTEMPTS):
        replies = await ask_for_bricks(task, api_key, level)
        if not replies:
            continue
        reply = replies[0]
        sentence = reply.sentence[:MAX_SENTENCE_CHARS]
        typed_words = words_of(typed)
        kept = sum(word in set(words_of(sentence)) for word in typed_words)
        if kept < KEPT_WORDS_SHARE * len(typed_words):
            continue
        plates, problem = _plates_of(sentence, reply)
        if plates:
            original = typed if words_of(sentence) != words_of(typed) else None
            return _Draft(sentence, plates, original)
        task = f"{typed_task(typed)}\nYour last reply was rejected: {problem}."
    raise InvalidInputError(UNSPLITTABLE)


async def write_sentences(db: AsyncSession, user_id: int, level: str, set_id: str,
                          count: int) -> list[BrickSentenceView]:
    """New sentences on the topic of one brick set, split and proofread: the ones that passed,
    which can be fewer than ``count``, or none."""
    brick_set = next((item for item in SETS if item["id"] == set_id and item["level"] == level), None)
    if brick_set is None:
        raise NotFoundError("This brick set does not exist at your level.")
    api_key = await _api_key(db, user_id)
    recent = await sentences_repo.shown_sentences(db, user_id, SentenceSource.GENERATED.value, AVOID_REPEATS)
    known = await sentences_repo.stored_keys(db, user_id)
    written = len(recent)
    avoid = [row.sentence for row in recent]
    await db.commit()
    # The expressions move on through the set, so each request practises other bricks.
    chunks = brick_set["chunks"]
    expressions = [chunks[(written + offset) % len(chunks)]["text"] for offset in range(EXPRESSIONS)]
    task = writing_task(level, brick_set["title"], brick_set["subtitle"], expressions, count, avoid)
    drafts: dict[str, _Draft] = {}
    for reply in await ask_for_bricks(task, api_key, level):
        key = text_key(reply.sentence)
        if key in known or key in drafts or len(reply.sentence) > MAX_SENTENCE_CHARS:
            continue
        plates, _ = _plates_of(reply.sentence, reply)
        if plates and well_punctuated(plates):
            drafts[key] = _Draft(reply.sentence, plates)
    chosen = list(drafts.values())[:count]
    if chosen:
        await proofread([draft.plates for draft in chosen], api_key)
    # A written sentence the proofreader rejects is never shown: it was ours to get right.
    accepted = [draft for draft in chosen if not draft.plates.doubted]
    return await _store(db, user_id, SentenceSource.GENERATED, accepted)


async def split_again(db: AsyncSession, user_id: int, level: str, sentence_id: int) -> BrickSentenceView:
    """Another try for a sentence that could not be split or whose swaps were not proofread."""
    row = await sentences_repo.sentence_by_id(db, user_id, sentence_id)
    if row is None:
        raise NotFoundError("This sentence does not exist.")
    api_key = await _api_key(db, user_id)
    sentence = row.sentence
    await db.commit()
    plates = (await _split_exactly([sentence], api_key, level)).get(text_key(sentence))
    if plates is None:
        raise InvalidInputError(UNSPLITTABLE)
    await proofread([plates], api_key)
    row.plates_json = plates.model_dump_json()
    await db.commit()
    return _view(row)


async def remove_sentence(db: AsyncSession, user_id: int, sentence_id: int) -> None:
    row = await sentences_repo.sentence_by_id(db, user_id, sentence_id)
    if row is None:
        raise NotFoundError("This sentence does not exist.")
    row.hidden = True
    await db.commit()


# ── Collected from the Tafel ──────────────────────────────────────────────


async def _uncollected(db: AsyncSession, user_id: int) -> tuple[list[_Draft], list[_Draft]]:
    """Corrected sentences on the Tafel that are not bricks yet, newest first: recent and older."""
    rows = await whiteboard_repo.learner_corrections_since(db, user_id, datetime.min)
    known = await sentences_repo.stored_keys(db, user_id)
    since = utc_now() - RECENT
    recent: list[_Draft] = []
    older: list[_Draft] = []
    for item in sorted(rows, key=lambda row: row.created_at, reverse=True):
        data = load_json(item.data_json, {})
        corrected = " ".join(str(data.get("corrected") or "").split())
        if not words_of(corrected) or len(corrected) > MAX_SENTENCE_CHARS:
            continue
        key = text_key(corrected)
        if key in known:
            continue
        known.add(key)
        original = " ".join(str(data.get("original") or "").split())[:MAX_SENTENCE_CHARS]
        draft = _Draft(corrected, None, original or None, item.created_at)
        (recent if item.created_at >= since else older).append(draft)
    return recent, older


async def list_sentences(db: AsyncSession, user_id: int, source: SentenceSource) -> BrickSentenceList:
    rows = await sentences_repo.shown_sentences(db, user_id, source.value, LIST_LIMIT)
    recent, older = await _uncollected(db, user_id)
    return BrickSentenceList(sentences=[_view(row) for row in rows], pending=len(recent), earlier=len(older))


async def collect_sentences(db: AsyncSession, user_id: int, level: str, earlier: bool) -> BrickSentenceList:
    """Split the next few Tafel sentences into bricks (one collection per learner at a time:
    a second open window gets the current list instead of paying for the same sentences)."""
    lock = _collecting.setdefault(user_id, asyncio.Lock())
    if not lock.locked():
        async with lock:
            recent, older = await _uncollected(db, user_id)
            batch = (older if earlier else recent)[:COLLECT_BATCH]
            if batch:
                api_key = await _api_key(db, user_id)
                await db.commit()
                found = await _split_exactly([draft.sentence for draft in batch], api_key, level)
                for draft in batch:
                    draft.plates = found.get(text_key(draft.sentence))
                await proofread([draft.plates for draft in batch if draft.plates], api_key)
                await _store(db, user_id, SentenceSource.TAFEL, batch)
    return await list_sentences(db, user_id, SentenceSource.TAFEL)
