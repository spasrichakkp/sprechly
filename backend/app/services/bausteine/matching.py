"""Was a chunk said in this turn, and with the right case? Pure text matching, no model call.

A hit needs every part of the chunk's pattern in one sentence (``across``: in one turn): its
words, a form of its verb, the reflexive pronoun, the preposition. The case is judged only on
the article or pronoun right after the preposition, and only when that word rules the required
case out; anything ambiguous counts as said correctly, so a good sentence is never "corrected".

A final -m or -n is never judged: "den Bus" is spoken much like "dem Bus", and in a live check
a spoken "auf dem Bus" was transcribed "auf den Bus". The transcript cannot show which was said.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

_WORD = re.compile(r"[\w-]+")
_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+")
_REFLEXIVE = frozenset({"mich", "dich", "sich", "uns", "euch", "mir", "dir"})
_CONTRACTIONS = {
    "an": {"am": "D", "ans": "A"},
    "auf": {"aufs": "A"},
    "bei": {"beim": "D"},
    "für": {"fürs": "A"},
    "in": {"im": "D", "ins": "A"},
    "um": {"ums": "A"},
    "von": {"vom": "D"},
    "vor": {"vorm": "D", "vors": "A"},
    "zu": {"zum": "D", "zur": "D"},
}


def _determiner_cases() -> dict[str, frozenset[str]]:
    """Which cases each article, pronoun or determiner form can be."""
    table = {
        "der": "NDG", "die": "NA", "das": "NA", "den": "AD", "dem": "D", "des": "G",
        "mich": "A", "dich": "A", "ihn": "A", "mir": "D", "dir": "D", "ihm": "D", "ihnen": "D",
        "uns": "AD", "euch": "AD", "sie": "NA", "es": "NA", "er": "N", "wen": "A", "wem": "D",
    }
    endings = {"": "NA", "e": "NA", "en": "AD", "em": "D", "er": "DG", "es": "G"}
    for stem in ("ein", "kein", "mein", "dein", "sein", "ihr", "unser", "unsr", "eur"):
        for ending, cases in endings.items():
            table[stem + ending] = cases
    table["ihr"] = "NAD"  # to her (D), your/her (possessive), you (plural)
    table["euer"] = "NA"
    strong = {"e": "NA", "en": "AD", "em": "D", "er": "NDG", "es": "NAG"}
    for stem in ("dies", "jed", "welch", "jen", "solch", "manch", "all"):
        for ending, cases in strong.items():
            table[stem + ending] = cases
    return {word: frozenset(cases) for word, cases in table.items()}


_DETERMINERS = _determiner_cases()
# The order in which a wrong case is reported when a word could be several.
_REPORT_ORDER = "ADNG"


_CONTRACTION_CASES = {word: case for forms in _CONTRACTIONS.values() for word, case in forms.items()}


def determiner_cases(word: str) -> frozenset[str] | None:
    """The cases an article, pronoun or determiner can be, or None for any other word."""
    return _DETERMINERS.get(word)


def contraction_case(word: str) -> str | None:
    """The case a preposition fused with its article ("im", "zur") carries, else None."""
    return _CONTRACTION_CASES.get(word)


@dataclass(frozen=True, slots=True)
class ChunkUse:
    """The chunk was said. ``misfit`` is the case actually used when it cannot be right;
    ``phrase`` is then the learner's own words from the preposition to its noun."""

    misfit: str | None = None
    phrase: str = ""


def _tokens(text: str) -> list[str]:
    return _WORD.findall(text)


def _has_words(words: Sequence[str], phrase: str) -> bool:
    wanted = phrase.split()
    return any(list(words[i : i + len(wanted)]) == wanted for i in range(len(words) - len(wanted) + 1))


def _has_verb(words: Sequence[str], pattern: Mapping[str, Any]) -> bool:
    forms, prefix, participle = pattern["verb"], pattern["prefix"], pattern["participle"]
    present = set(words)
    if not prefix:
        return not present.isdisjoint([*forms, *participle])
    joined = {prefix + form for form in forms} | {prefix + form for form in participle}
    joined |= {f"{prefix}zu{form}" for form in forms if form.endswith("n")}
    split = prefix in present and not present.isdisjoint(forms)
    return split or not present.isdisjoint(joined)


def _compounds(preposition: str) -> set[str]:
    """darauf, worauf, damit, womit …: the preposition without a noun phrase after it."""
    linking = "r" if preposition[0] in "aeiouäöü" else ""
    return {f"da{linking}{preposition}", f"wo{linking}{preposition}"}


def _preposition_cases(sentence: Sequence[str], words: Sequence[str], pattern: Mapping[str, Any]) -> list[ChunkUse] | None:
    """One verdict per place the preposition occurs; None when it does not occur."""
    preposition, required = pattern["preposition"], pattern["case"]
    contractions = _CONTRACTIONS.get(preposition, {})
    accepted = {required, *pattern["also"]}
    found: list[ChunkUse] = []
    for index, word in enumerate(words):
        if word in contractions:
            used = contractions[word]
            fits = not required or used in accepted
            found.append(ChunkUse() if fits else ChunkUse(used, _phrase(sentence, index)))
        elif word == preposition:
            following = words[index + 1] if index + 1 < len(words) else ""
            cases = _DETERMINERS.get(following)
            if not required or cases is None or (cases | _nasal_twin_cases(following)) & accepted:
                found.append(ChunkUse())
            else:
                used = next(case for case in _REPORT_ORDER if case in cases)
                found.append(ChunkUse(used, _phrase(sentence, index)))
        elif word in _compounds(preposition):
            found.append(ChunkUse())
    return found or None


def _nasal_twin_cases(word: str) -> frozenset[str]:
    """The cases of the determiner that sounds like ``word`` with -m and -n swapped."""
    twin = {"m": "n", "n": "m"}.get(word[-1:])
    return _DETERMINERS.get(word[:-1] + twin, frozenset()) if twin else frozenset()


def _phrase(sentence: Sequence[str], start: int) -> str:
    """The learner's words from the preposition up to the first noun (capitalised), at most four."""
    end = min(start + 2, len(sentence))
    for index in range(start + 1, min(start + 5, len(sentence))):
        if sentence[index][:1].isupper():
            end = index + 1
            break
    return " ".join(sentence[start:end])


def _in_sentence(sentence: Sequence[str], pattern: Mapping[str, Any], check_words: bool) -> ChunkUse | None:
    words = [word.lower() for word in sentence]
    if check_words and not all(
        any(_has_words(words, option) for option in group) for group in pattern["requires"]
    ):
        return None
    if pattern["verb"] and not _has_verb(words, pattern):
        return None
    if pattern["reflexive"] and _REFLEXIVE.isdisjoint(words):
        return None
    if not pattern["preposition"]:
        return ChunkUse()
    verdicts = _preposition_cases(sentence, words, pattern)
    if verdicts is None:
        return None
    return next((use for use in verdicts if use.misfit is None), verdicts[0])


def find_use(text: str, pattern: Mapping[str, Any]) -> ChunkUse | None:
    """How the chunk appears in one turn, or None. A correct sentence wins over a wrong one."""
    sentences = [_tokens(part) for part in _SENTENCE_END.split(text.strip())]
    whole = [word for sentence in sentences for word in sentence]
    if len(whole) < pattern["min_words"]:
        return None
    if pattern["across"]:
        lowered = [word.lower() for word in whole]
        if not all(any(_has_words(lowered, option) for option in group) for group in pattern["requires"]):
            return None
        return _in_sentence(whole, pattern, check_words=False)
    uses = [use for sentence in sentences if (use := _in_sentence(sentence, pattern, check_words=True))]
    return next((use for use in uses if use.misfit is None), uses[0] if uses else None)
