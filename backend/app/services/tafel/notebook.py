"""A Tafel correction in the learner's notebook: mistake entries, review cards, mastery.

Each fix becomes one ``MiraMistake`` (Fehlernotizbuch) and one "find and fix"
``Flashcard``; a repeated fix reopens its entry instead of duplicating it. Three
correct reviews in a row mark the entries behind a card as mastered.
"""

import json
from datetime import date
from typing import Any

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.flashcard import Flashcard
from app.models.mira import MiraMistake, MiraWhiteboardItem
from app.repositories import flashcards as cards_repo
from app.repositories import mistakes as mistakes_repo
from app.repositories import whiteboard as whiteboard_repo
from app.repositories.study_plans import active_study_plan_id
from app.schemas.tafel import LiveCorrection, LiveErrorFix
from app.services.tafel.analysis import fold_text

# Flashcard.source for "find and fix" review cards made from live Tafel corrections.
TAFEL_CARD_SOURCE = "tafel"


def _fix_reason(fix: LiveErrorFix) -> str:
    """One readable line for the notebook: the rule first, then this sentence's fix."""
    return f"{fix.rule_name}: {fix.explanation}" if fix.rule_name else fix.explanation


def _card_back_notes(fix: LiveErrorFix) -> str:
    lines = [fix.explanation]
    if fix.rule_name or fix.rule:
        lines.append("📘 " + " – ".join(part for part in (fix.rule_name, fix.rule) if part))
    if fix.example:
        lines.append(f"✓ {fix.example}")
    return "\n".join(lines)


async def save_learner_correction(
    db: AsyncSession, *, user_id: int, scenario_id: str, correction: dict[str, Any]
) -> None:
    """Persist a live correction so it comes back for practice, not only on the Tafel.

    Writes the Tafel card, one notebook entry per fix (feeding Mira's learner
    context) and one "find and fix" review card per fix. A fix the learner
    already has is not duplicated: its notebook entry is reopened and its card
    is due again today, because the mistake came back. A rewrite has no fixes,
    so only its Tafel card is saved: it names no mistake to drill.
    """
    parsed = LiveCorrection.model_validate(correction)
    owner = await whiteboard_repo.item_owner(db, correction["id"])
    if owner is not None and owner != user_id:
        logger.warning(json.dumps({"event": "tafel_card_id_taken", "user_id": user_id, "correction_id": correction["id"]}))
    if owner is None:
        db.add(
            MiraWhiteboardItem(
                id=correction["id"],
                user_id=user_id,
                scenario_id=scenario_id,
                item_type="learner_correction",
                data_json=json.dumps(correction, ensure_ascii=False),
                created_by="mira",
            )
        )

    if not parsed.fixes:
        await db.commit()
        return

    categories = {fix.category.value for fix in parsed.fixes}
    mistakes = {
        (row.category, fold_text(row.original_text), fold_text(row.corrected_text)): row
        for row in await mistakes_repo.mistakes_in_categories(db, user_id, categories)
    }
    cards = {card_key(row): row for row in await cards_repo.cards_from(db, user_id, TAFEL_CARD_SOURCE)}
    study_plan_id = await active_study_plan_id(db, user_id)
    if study_plan_id is None:
        logger.warning(
            json.dumps({"event": "tafel_cards_skipped", "reason": "no_active_study_plan",
                        "user_id": user_id, "correction_id": correction["id"]})
        )

    for fix in parsed.fixes:
        mistake_key = (fix.category.value, fold_text(fix.wrong), fold_text(fix.right))
        if mistake := mistakes.get(mistake_key):
            mistake.mastered = False
        else:
            mistakes[mistake_key] = MiraMistake(
                user_id=user_id,
                original_text=fix.wrong,
                corrected_text=fix.right,
                category=fix.category.value,
                reason_english=_fix_reason(fix),
                retry_prompt=fix.example,
                mastered=False,
            )
            db.add(mistakes[mistake_key])

        if study_plan_id is None:
            continue
        fix_card_key = (fold_text(fix.wrong), fold_text(fix.right))
        if card := cards.get(fix_card_key):
            card.repetitions = 0
            card.interval = 0
            card.next_review = date.today()
        else:
            cards[fix_card_key] = Flashcard(
                user_id=user_id,
                study_plan_id=study_plan_id,
                source=TAFEL_CARD_SOURCE,
                word=fix.wrong,
                definition=fix.right,
                translation=parsed.original[:255],
                example_sentence=_card_back_notes(fix),
                next_review=date.today(),
            )
            db.add(cards[fix_card_key])

    await db.commit()


# A Tafel mistake counts as mastered once its review card was recalled correctly this
# many times in a row (SM-2 repetitions). It reopens when the mistake comes back in a
# conversation (save_learner_correction) or when the card is failed.
MASTERY_REVIEWS = 3



def card_key(card: Flashcard) -> tuple[str, str]:
    """What links a Tafel review card to its notebook entries: wrong and right form."""
    return fold_text(card.word), fold_text(card.definition)


def mistake_key(mistake: MiraMistake) -> tuple[str, str]:
    return fold_text(mistake.original_text), fold_text(mistake.corrected_text)


def card_matches_mistake(card: Flashcard, mistake: MiraMistake) -> bool:
    return card_key(card) == mistake_key(mistake)


async def sync_mastery_with_card(db: AsyncSession, card: Flashcard) -> bool:
    """Mark the notebook entries behind a reviewed Tafel card (un)mastered.

    Returns True when this review made them mastered.
    """
    if card.source != TAFEL_CARD_SOURCE:
        return False
    mastered = card.repetitions >= MASTERY_REVIEWS
    rows = [row for row in await mistakes_repo.all_mistakes(db, card.user_id) if card_matches_mistake(card, row)]
    newly_mastered = mastered and any(not row.mastered for row in rows)
    for row in rows:
        row.mastered = mastered
    return newly_mastered
