"""Shuffle headlines, ads, options and word banks after generation, keys remapped.

Models tend to put the right answer first or in text order (a, b, c …). Real telc
papers spread them, so the order is randomised on the server and every key follows.
Explanations never name letters (the prompt forbids it), so they stay true.
"""

import random

from pydantic import BaseModel

from app.content.telc_written import LETTERS
from app.schemas.mock_exam import (
    ChoiceQuestion,
    GapChoice,
    Lesen1Content,
    Lesen2Content,
    Lesen3Content,
    Sprachbausteine1Content,
    Sprachbausteine2Content,
)


def _permutation(size: int, rng: random.Random) -> list[int]:
    order = list(range(size))
    rng.shuffle(order)
    return order  # order[new_index] = old_index


def _remap(order: list[int]) -> dict[str, str]:
    return {LETTERS[old]: LETTERS[new] for new, old in enumerate(order)}


def _shuffle_options(item: ChoiceQuestion | GapChoice, rng: random.Random) -> None:
    order = _permutation(len(item.options), rng)
    item.options = [item.options[old] for old in order]
    item.answer = _remap(order).get(item.answer, item.answer)


def shuffled(content: BaseModel, rng: random.Random | None = None) -> BaseModel:
    """A copy of the content with a random order of choices; the keys still point to the same text."""
    rng = rng or random.SystemRandom()
    content = content.model_copy(deep=True)
    if isinstance(content, Lesen1Content):
        order = _permutation(len(content.headlines), rng)
        content.headlines = [content.headlines[old] for old in order]
        remap = _remap(order)
        for text in content.texts:
            text.answer = remap.get(text.answer, text.answer)
    elif isinstance(content, Lesen3Content):
        order = _permutation(len(content.ads), rng)
        content.ads = [content.ads[old] for old in order]
        remap = _remap(order)
        for situation in content.situations:
            situation.answer = remap.get(situation.answer, situation.answer)  # x stays x
    elif isinstance(content, Sprachbausteine2Content):
        order = _permutation(len(content.words), rng)
        content.words = [content.words[old] for old in order]
        remap = _remap(order)
        for gap in content.gaps:
            gap.answer = remap.get(gap.answer, gap.answer)
    elif isinstance(content, Lesen2Content):
        for question in content.questions:
            _shuffle_options(question, rng)
    elif isinstance(content, Sprachbausteine1Content):
        for gap in content.gaps:
            _shuffle_options(gap, rng)
    return content
