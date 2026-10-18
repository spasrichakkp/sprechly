"""SuperMemo SM-2: the next review date of a card from the learner's rating (0–5)."""

from datetime import date, timedelta

from app.models.flashcard import Flashcard

MIN_EASE_FACTOR = 1.3


def sm2_update(card: Flashcard, quality: int) -> Flashcard:
    """Apply one review: below 3 restarts the card, 3–5 lengthens its interval."""
    if quality < 3:
        card.repetitions = 0
        card.interval = 1
    else:
        if card.repetitions == 0:
            card.interval = 1
        elif card.repetitions == 1:
            card.interval = 6
        else:
            card.interval = round(card.interval * card.ease_factor)
        card.repetitions += 1

    card.ease_factor = max(
        MIN_EASE_FACTOR,
        card.ease_factor + 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02),
    )
    card.next_review = date.today() + timedelta(days=card.interval)
    return card
