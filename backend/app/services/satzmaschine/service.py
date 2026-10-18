"""Long texts in two steps.

``prepare_text`` splits a text of up to ~15,000 words into numbered sentences and says
which ones are already cached: no model call, so the browser can show the whole text at
once. ``analyze_sentences`` then reads a batch of sentences (the ones the learner is
looking at): cached readings come back at once, the rest get one model call each.

The cache read is committed before any model call, and new readings are saved in one
short transaction afterwards (SQLite: no write lock during slow calls).
"""

import asyncio

from loguru import logger
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import InvalidInputError
from app.repositories import satz_analyses as cache
from app.schemas.satzmaschine import (
    MAX_FRESH_PER_BATCH,
    MAX_SENTENCE_CHARS,
    MAX_SENTENCES,
    MAX_TEXT_WORDS,
    SatzAnalysisResponse,
    SatzPreparedSentence,
    SatzPrepareResponse,
    SatzReading,
    SatzSentenceParse,
)
from app.services.learner.api_keys import learner_openrouter_key
from app.services.satzmaschine.analysis import SatzAnalysisError, analyze_sentence
from app.services.satzmaschine.sentences import fold_words, sentence_hash, split_paragraphs

PARALLEL_CALLS = 4
NO_KEY = (
    "Für neue Texte brauchst du einen eigenen OpenRouter-Schlüssel (Einstellungen → Dein Konto). "
    "Die Beispieltexte funktionieren auch ohne."
)
TOO_LONG = f"Dieser Satz ist zu lang für die Analyse (höchstens {MAX_SENTENCE_CHARS} Zeichen)."


async def prepare_text(
    db: AsyncSession, user_id: int, text: str, *, level: str, explanation_language: str
) -> SatzPrepareResponse:
    numbered = split_paragraphs(text)
    if not numbered:
        raise InvalidInputError("Bitte gib einen deutschen Text ein.")
    words = sum(len(fold_words(sentence)) for _, sentence in numbered)
    if words > MAX_TEXT_WORDS:
        raise InvalidInputError(f"Bitte höchstens {MAX_TEXT_WORDS:,} Wörter auf einmal (dein Text: {words:,}).".replace(",", "."))
    if len(numbered) > MAX_SENTENCES:
        raise InvalidInputError(f"Bitte höchstens {MAX_SENTENCES:,} Sätze auf einmal.".replace(",", "."))
    hashes = [sentence_hash(sentence, level, explanation_language) for _, sentence in numbered]
    stored = await cache.cached_hashes(db, user_id, set(hashes))
    await db.commit()

    sentences = [
        SatzPreparedSentence(
            id=f"s{index}",
            paragraph=paragraph,
            text=sentence,
            cached=key in stored,
            error=TOO_LONG if len(sentence) > MAX_SENTENCE_CHARS else None,
        )
        for index, (key, (paragraph, sentence)) in enumerate(zip(hashes, numbered, strict=True), start=1)
    ]
    return SatzPrepareResponse(text=_joined(numbered), words=words, sentences=sentences)


async def _analyse_missing(
    missing: dict[str, str], api_key: str, level: str, explanation_language: str
) -> dict[str, SatzSentenceParse | str]:
    limit = asyncio.Semaphore(PARALLEL_CALLS)

    async def one(text_hash: str, sentence: str) -> tuple[str, SatzSentenceParse | str]:
        async with limit:
            try:
                return text_hash, await analyze_sentence(sentence, api_key, level, explanation_language)
            except SatzAnalysisError as err:
                return text_hash, err.detail

    return dict(await asyncio.gather(*(one(key, sentence) for key, sentence in missing.items())))


def _cached_parse(raw: str) -> SatzSentenceParse | None:
    try:
        return SatzSentenceParse.model_validate_json(raw)
    except ValidationError:
        logger.warning("Stored Satzmaschine analysis no longer matches the schema; analysing again")
        return None


async def analyze_sentences(
    db: AsyncSession, user_id: int, sentences: list[str], *, level: str, explanation_language: str
) -> SatzAnalysisResponse:
    hashes = [sentence_hash(sentence, level, explanation_language) for sentence in sentences]
    stored = await cache.cached_analyses(db, user_id, set(hashes))
    parses: dict[str, SatzSentenceParse | str] = {}
    for key, raw in stored.items():
        parse = _cached_parse(raw)
        if parse is not None:
            parses[key] = parse
    missing = {key: sentence for key, sentence in zip(hashes, sentences, strict=True) if key not in parses}
    if len(missing) > MAX_FRESH_PER_BATCH:
        raise InvalidInputError(f"Bitte höchstens {MAX_FRESH_PER_BATCH} neue Sätze pro Anfrage.")
    api_key = await learner_openrouter_key(db, user_id) if missing else None
    await db.commit()  # end the read before the model calls

    cached_count = sum(1 for key in hashes if key in parses)
    key_missing = bool(missing) and not api_key
    if missing and api_key:
        fresh = await _analyse_missing(missing, api_key, level, explanation_language)
        parses.update(fresh)
        saved = [key for key, value in fresh.items() if isinstance(value, SatzSentenceParse)]
        for key in saved:
            await cache.save_analysis(
                db,
                user_id=user_id,
                text_hash=key,
                sentence_text=missing[key],
                analysis_json=parses[key].model_dump_json(),  # type: ignore[union-attr]
                model=settings.MIRA_SATZMASCHINE_MODEL,
            )
        if saved:
            await db.commit()
    elif key_missing:
        parses.update(dict.fromkeys(missing, NO_KEY))

    result: list[SatzReading] = []
    for key, sentence in zip(hashes, sentences, strict=True):
        value = parses[key]
        if isinstance(value, SatzSentenceParse):
            result.append(SatzReading(text=sentence, **value.model_dump()))
        else:
            result.append(SatzReading(text=sentence, error=value))
    return SatzAnalysisResponse(sentences=result, cached_sentences=cached_count, key_missing=key_missing)


def _joined(numbered: list[tuple[int, str]]) -> str:
    paragraphs: dict[int, list[str]] = {}
    for paragraph, sentence in numbered:
        paragraphs.setdefault(paragraph, []).append(sentence)
    return "\n\n".join(" ".join(sentences) for sentences in paragraphs.values())
