"""Compact constructors for the Bausteine chunk records, practice sentences and voice patterns.

The record shape is the design system's "Chunk data"; ``spoken`` describes how a learner's
transcribed turn shows that the chunk was said (``app.services.bausteine.matching``).
"""

import re
from typing import Any

Brick = dict[str, Any]
CASE_NAMES = ("N", "A", "D", "G")


def spoken(
    *requires: str,
    verb: str = "",
    prefix: str = "",
    participle: str = "",
    reflexive: bool = False,
    preposition: str = "",
    case: str = "",
    also: str = "",
    across: bool = False,
    min_words: int = 1,
) -> dict[str, Any]:
    """How the chunk shows up in speech.

    Each ``requires`` item is a word group with alternatives separated by ``|``; every
    group must occur. ``verb`` lists the finite forms and the infinitive without the
    separable ``prefix``. ``case`` is checked on the word after ``preposition``; ``also``
    names further cases that are accepted there. ``across`` lets the groups sit in
    different sentences of one turn.
    """
    return {
        "requires": [group.split("|") for group in requires],
        "verb": verb.split(),
        "prefix": prefix,
        "participle": participle.split(),
        "reflexive": reflexive,
        "preposition": preposition,
        "case": case,
        "also": list(also),
        "across": across,
        "min_words": min_words,
    }


def _plain(text: str) -> str:
    return " ".join(re.findall(r"[\w-]+", text.lower()))


def chunk(
    chunk_id: str,
    family: str,
    text: str,
    gloss: str,
    example: str,
    example_gloss: str,
    *,
    needs: str = "",
    fills: str | None = None,
    order: str | None = None,
    separable: tuple[str, str] | None = None,
    forms: tuple[str, str, str, str] | None = None,
    partner: tuple[str, str, str, str] | None = None,
    clause: tuple[str, str] | None = None,
    said: dict[str, Any] | None = None,
    register: str = "neutral",
) -> dict[str, Any]:
    """One chunk record. ``partner``/``forms`` are the N, A, D, G forms of a noun phrase;
    ``clause`` is (right, wrong) word order after a chunk that moves the verb."""
    return {
        "id": chunk_id,
        "family": family,
        "text": text,
        "gloss": gloss,
        "example": example,
        "example_gloss": example_gloss,
        "needs": list(needs),
        "fills": fills,
        "order": order,
        "separable": {"prefix": separable[0], "stem": separable[1]} if separable else None,
        "forms": dict(zip(CASE_NAMES, forms, strict=True)) if forms else None,
        "partner": dict(zip(CASE_NAMES, partner, strict=True)) if partner else None,
        "clause": {"right": clause[0], "wrong": clause[1]} if clause else None,
        "spoken": said or spoken(_plain(text)),
        "register": register,
        # Cases and prepositions have not been checked against DWDS or Duden yet.
        "verified_by": None,
    }


def _brick(text: str, family: str, **extra: Any) -> Brick:
    return {"text": text, "family": family, **{key: value for key, value in extra.items() if value}}


def verb(text: str, part: str = "", needs: str = "") -> Brick:
    return _brick(text, "verb", part=part, needs=list(needs))


def noun(text: str, fills: str) -> Brick:
    return _brick(text, "nomen", fills=fills)


def adverb(text: str, needs: str = "") -> Brick:
    return _brick(text, "angabe", needs=list(needs))


def connector(text: str, order: str, needs: str = "") -> Brick:
    return _brick(text, "konnektor", order=order, needs=list(needs))


def one(*bricks: Brick) -> dict[str, Any]:
    """One constituent: a brick, or a coupled group that moves together. It may open the Vorfeld."""
    return {"bricks": list(bricks), "can_open": True}


def inner(*bricks: Brick) -> dict[str, Any]:
    """A constituent that stays in the Mittelfeld (a reflexive pronoun, a verb's noun)."""
    return {"bricks": list(bricks), "can_open": False}


def sentence(
    sentence_id: str,
    chunk_id: str,
    kind: str,
    text: str,
    gloss: str,
    *,
    left: Brick,
    middle: tuple[dict[str, Any], ...],
    right: Brick | None = None,
    opens: int | None = None,
) -> dict[str, Any]:
    """A sentence for the baseplate. ``left`` is Verb ① (or the Konnektor), ``right`` Verb ②,
    ``middle`` the other constituents in their usual Mittelfeld order; in a Hauptsatz
    ``opens`` is the index of the one the model sentence puts into the Vorfeld."""
    return {
        "id": sentence_id,
        "chunk_id": chunk_id,
        "kind": kind,
        "sentence": text,
        "gloss": gloss,
        "left": left,
        "right": right,
        "middle": list(middle),
        "opens": opens,
    }
