"""Board notes from a spoken sentence: sentence bracket (Satzklammer / V2), noun
genders (der/die/das) and preposition cases, drawn while Mira speaks.
"""

import re
from collections.abc import Callable, Sequence

from app.content.german_grammar import (
    AKKUSATIV_PREPOSITIONS,
    AKKUSATIV_RULE_CARD,
    AUXILIARY_VERBS,
    DATIV_PREPOSITIONS,
    DATIV_RULE_CARD,
    GENUS_MARKERS,
    GERMAN_NOUNS,
    MODAL_VERBS,
    SEPARABLE_PREFIXES,
    SUBORDINATE_CONJUNCTIONS,
)
from app.schemas.tutor import BoardAction

_NON_WORD = re.compile(r"[^\w]")
_WORD = re.compile(r"\b\w+\b")
_SENTENCE_END = re.compile(r"[.!?]\s*")

Bracket = dict[str, str]


def _bare(token: str) -> str:
    """A token in lower case without punctuation, as the word lists store it."""
    return _NON_WORD.sub("", token.lower())


def _finite_verb_at(tokens: Sequence[str], words: frozenset[str]) -> int | None:
    """Index of the first verb from ``words`` with something before and after it."""
    return next((i for i, token in enumerate(tokens) if 0 < i < len(tokens) - 1 and _bare(token) in words), None)


def _subordinate_clause(tokens: Sequence[str]) -> Bracket | None:
    """weil/dass/wenn …: the conjugated verb goes to the end."""
    index = next((i for i, token in enumerate(tokens) if _bare(token) in SUBORDINATE_CONJUNCTIONS), -1)
    if not 0 <= index < len(tokens) - 2:
        return None
    clause = tokens[index + 1 :]
    return {
        "vorfeld": f"{tokens[index]} (Nebensatz-Einleitung)",
        "verb": "⚠️ [Position 2 bleibt leer]",
        "mittelfeld": " ".join(clause[:-1]),
        "satzende": f"{clause[-1]} (Verb am Satzende!)",
    }


def _modal_verb(tokens: Sequence[str]) -> Bracket | None:
    """Modalverb in position 2, infinitive at the end."""
    index = _finite_verb_at(tokens, MODAL_VERBS)
    if index is None:
        return None
    return {
        "vorfeld": " ".join(tokens[:index]) or "[Vorfeld / Subjekt]",
        "verb": f"{tokens[index]} (Modalverb V2)",
        "mittelfeld": " ".join(tokens[index + 1 : -1]) or "—",
        "satzende": f"{tokens[-1]} (Infinitiv am Satzende)",
    }


def _perfekt(tokens: Sequence[str]) -> Bracket | None:
    """Hilfsverb in position 2, Partizip II at the end."""
    last = _bare(tokens[-1])
    if len(last) < 4 or not (last.startswith("ge") or last.endswith("t") or last.endswith("en")):
        return None
    index = _finite_verb_at(tokens, AUXILIARY_VERBS)
    if index is None:
        return None
    return {
        "vorfeld": " ".join(tokens[:index]) or "[Vorfeld]",
        "verb": f"{tokens[index]} (Hilfsverb V2)",
        "mittelfeld": " ".join(tokens[index + 1 : -1]) or "—",
        "satzende": f"{tokens[-1]} (Partizip II)",
    }


def _separable_verb(tokens: Sequence[str]) -> Bracket | None:
    """"Ich rufe dich morgen an.": the prefix closes the bracket."""
    if _bare(tokens[-1]) not in SEPARABLE_PREFIXES:
        return None
    return {
        "vorfeld": tokens[0],
        "verb": f"{tokens[1]} (Finites Verb V2)",
        "mittelfeld": " ".join(tokens[2:-1]) or "—",
        "satzende": f"{tokens[-1]} (Trennbares Präfix)",
    }


def _main_clause(tokens: Sequence[str]) -> Bracket:
    """Any other statement: the verb in position 2."""
    return {
        "vorfeld": tokens[0],
        "verb": f"{tokens[1]} (Position 2 - V2 Regel)",
        "mittelfeld": " ".join(tokens[2:]),
        "satzende": ".",
    }


# Tried in order; the plain V2 main clause always fits.
_BRACKET_PATTERNS: tuple[Callable[[Sequence[str]], Bracket | None], ...] = (
    _subordinate_clause,
    _modal_verb,
    _perfekt,
    _separable_verb,
    _main_clause,
)


def sentence_bracket(text: str) -> BoardAction | None:
    """The Satzklammer of the first sentence with at least three words."""
    for sentence in _SENTENCE_END.split(text.strip()):
        tokens = sentence.split()
        if len(tokens) >= 3:
            bracket = next(found for pattern in _BRACKET_PATTERNS if (found := pattern(tokens)) is not None)
            return BoardAction(action="create_sentence_bracket", bracket_data=bracket)
    return None


def noun_gender_card(words: Sequence[str]) -> BoardAction | None:
    """Article, gender and plural of the first known noun (der = blue, die = pink, das = green)."""
    noun = next((GERMAN_NOUNS[word] for word in words if word in GERMAN_NOUNS), None)
    if noun is None:
        return None
    article, singular, plural, genus, color = noun
    return BoardAction(
        action="create_sticky",
        color=color,
        title=f"{GENUS_MARKERS.get(genus, '🟩')} {article} {singular} ({genus.capitalize()})",
        text=(
            f"• Artikel: {article} (Genus: {genus})\n"
            f"• Nomen: {singular}\n"
            f"• Plural: die {plural}\n"
            f"• B1-Tipp: Lerne Nomen immer mit Artikel und Plural!"
        ),
    )


def preposition_case_card(words: Sequence[str]) -> BoardAction | None:
    """The Dativ (or else Akkusativ) rule when a preposition with a fixed case is used."""
    present = set(words)
    card = (
        DATIV_RULE_CARD
        if present & DATIV_PREPOSITIONS
        else AKKUSATIV_RULE_CARD
        if present & AKKUSATIV_PREPOSITIONS
        else None
    )
    if card is None:
        return None
    color, title, text = card
    return BoardAction(action="create_sticky", color=color, title=title, text=text)


def extract_live_board_actions(
    spoken_text: str,
    user_speech: str = "",
    include_sentence_bracket: bool = True,
) -> list[BoardAction]:
    """Analyze a spoken turn and extract coordinated drawing actions for the Scratchpad (Tafel).

    A transcript of Mira's own reply is not evidence that a sentence is the learner's
    mistake, so live conversation opts out of the sentence bracket; the learner can open
    a deliberate correction diagram from the exam report.
    """
    words = [_bare(word) for word in _WORD.findall((user_speech + " " + spoken_text).strip())]
    actions = [
        action
        for action in (
            sentence_bracket(spoken_text) if include_sentence_bracket else None,
            noun_gender_card(words),
        )
        if action is not None
    ]
    # At most two notes: the case card only joins when there is room.
    if len(actions) < 2 and (case_card := preposition_case_card(words)) is not None:
        actions.append(case_card)
    return actions
