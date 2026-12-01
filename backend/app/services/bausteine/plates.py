"""From a model's reply to plates: a sentence's clauses with their bricks in the five fields.

Pure logic. The model only says which words form a brick and which bricks are verbs. Fields
follow from where the verbs stand, and German fixes some cases and verb orders, so those are
taken from the words themselves instead of the model's labels.
"""

import re

from app.content.bausteine import CHUNKS
from app.schemas.brick_sentences import (
    PlateClause,
    Plates,
    ReplyBrick,
    ReplySentence,
    SentenceBrick,
    SwapOption,
)
from app.services.bausteine.matching import contraction_case, determiner_cases

MAX_OPTIONS = 3
MAX_OPTION_CHARS = 60
FIELDS = ("p0", "vf", "lk", "mf", "rk", "nf")

FAMILIES = frozenset({"verb", "nomen", "konnektor", "angabe", "redemittel"})
_CASES = "NADG"
_ORDERS = frozenset({"end", "invert", "zero"})

_COORDINATING = frozenset("und aber oder denn sondern".split())
_SUBORDINATING = frozenset(
    "weil dass ob wenn obwohl da damit als bevor nachdem während bis sobald solange falls seit "
    "seitdem indem sodass um ohne statt anstatt".split()
)
# Words that always open a Nebensatz, so a reply that forgot to start one there is repaired
# ("damit" can also mean "with that", so it is not one of them).
_ALWAYS_SUBORDINATING = frozenset("weil dass ob wenn obwohl nachdem bevor sobald falls sodass".split())
# German wants a comma before these even between two main clauses.
_COMMA_CONNECTORS = frozenset("aber sondern denn".split())
_INVERTING = frozenset(
    "deshalb deswegen daher darum trotzdem dennoch folglich außerdem jedoch allerdings zudem sonst".split()
)
_VERB_ORDER = {
    **dict.fromkeys(_COORDINATING, "zero"),
    **dict.fromkeys(_SUBORDINATING, "end"),
    **dict.fromkeys(_INVERTING, "invert"),
}
# Relative and question words that open a Nebensatz without being a Konnektor.
_CLAUSE_OPENERS = frozenset(
    "der die das den dem deren dessen denen welcher welche welches welchen welchem was wo wie wer wen wem "
    "warum wann wohin woher".split()
)

_FIXED_CASE = {
    **dict.fromkeys("für um durch gegen ohne".split(), "A"),
    **dict.fromkeys("mit nach von zu bei aus seit gegenüber".split(), "D"),
    **dict.fromkeys("trotz wegen während statt".split(), "G"),
}
_TWO_WAY = frozenset("an auf in über unter vor hinter neben zwischen".split())
_PREPOSITIONS = frozenset(_FIXED_CASE) | _TWO_WAY

_PERSONAL = frozenset("ich du er sie es wir ihr man".split())
_LOWERCASE_NOUN_PHRASES = frozenset("jemand niemand etwas nichts alles viele einige beide wenige".split())
_REFLEXIVE_OR_PERSONAL = _PERSONAL | frozenset("mich dich sich uns euch mir dir ihn ihm ihnen".split())
_FIXED_CHUNKS = frozenset(chunk["text"].casefold() for chunk in CHUNKS.values())

_WORD = re.compile(r"\w+(?:['’]\w+)*")
_SENTENCE_END = re.compile(r"[.!?…]")
_CLAUSE_BREAK = re.compile(r"[,;:.!?…–—]")


class SplitProblem(ValueError):
    """Why a reply cannot be shown as plates (the text goes back to the model on a retry)."""


def words_of(text: str) -> list[str]:
    return [word.casefold() for word in _WORD.findall(text)]


def _first_word(text: str) -> str:
    words = words_of(text)
    return words[0] if words else ""


def _aligned(sentence: str, bricks: list[ReplyBrick]) -> list[tuple[ReplyBrick, str]]:
    """Each brick with the punctuation after it, its text copied from the sentence. Raises
    unless the bricks are exactly the sentence's words in order."""
    bricks = [brick for brick in bricks if _WORD.search(brick.text)]
    found = list(_WORD.finditer(sentence))
    if not bricks or [word for brick in bricks for word in words_of(brick.text)] != words_of(sentence):
        raise SplitProblem("the bricks must be exactly the sentence's words, in order")
    spans = []
    index = 0
    for brick in bricks:
        length = len(_WORD.findall(brick.text))
        spans.append((found[index].start(), found[index + length - 1].end()))
        index += length
    result = []
    for position, (brick, (start, end)) in enumerate(zip(bricks, spans, strict=True)):
        following = spans[position + 1][0] if position + 1 < len(spans) else len(sentence)
        tail = sentence[end:following].strip()
        result.append((brick.model_copy(update={"text": sentence[start:end]}), tail))
    return result


def _merge_articles(bricks: list[tuple[ReplyBrick, str]]) -> list[tuple[ReplyBrick, str]]:
    """"der" and "Meinung" sent apart are one noun phrase: its article carries the case."""
    merged: list[tuple[ReplyBrick, str]] = []
    for brick, tail in bricks:
        if merged and not merged[-1][1]:
            article = merged[-1][0]
            word = article.text.casefold()
            if (determiner_cases(word) is not None and word not in _REFLEXIVE_OR_PERSONAL and brick.text[0].isupper()
                    and not brick.starts and not brick.verb and determiner_cases(_first_word(brick.text)) is None):
                noun = article.model_copy(update={
                    "text": f"{article.text} {brick.text}", "family": "nomen",
                    "fills": brick.fills or article.fills,
                    "alternatives": [alternative for alternative in brick.alternatives
                                     if determiner_cases(_first_word(alternative.text)) is not None],
                })
                merged[-1] = (noun, tail)
                continue
        merged.append((brick, tail))
    return merged


def _is_preposition(brick: ReplyBrick) -> bool:
    word = brick.text.casefold()
    return ((word in _PREPOSITIONS or contraction_case(word) is not None) and not brick.verb
            and brick.family != "konnektor" and brick.starts != "sub")


def _preposition_case(preposition: str, noun: ReplyBrick, labelled: str) -> str:
    """The case a preposition takes here: fixed by the word, else shown by the article, else
    the model's label; empty when none of these settles it."""
    preposition = preposition.casefold()
    if fixed := contraction_case(preposition) or _FIXED_CASE.get(preposition):
        return fixed
    shown = (determiner_cases(_first_word(noun.text)) or frozenset()) & {"A", "D"}
    if len(shown) == 1:
        return next(iter(shown))
    return next((case for case in (noun.fills + labelled) if case in "AD"), "")


def _split_preposition(brick: ReplyBrick) -> list[ReplyBrick]:
    """ "an dem Kurs" as one brick → the preposition and its noun, which couple."""
    words = brick.text.split()
    if (len(words) < 2 or words[0].casefold() not in _PREPOSITIONS or brick.verb or brick.starts == "sub"
            or brick.family not in {"nomen", "angabe", "verb"} or brick.text.casefold() in _FIXED_CHUNKS
            or determiner_cases(words[1].casefold()) is None):
        return [brick]
    head = words[0].casefold()
    swaps = [
        alternative.model_copy(update={"text": alternative.text.split(maxsplit=1)[1]})
        for alternative in brick.alternatives
        if len(alternative.text.split()) > 1 and alternative.text.split()[0].casefold() == head
    ]
    preposition = ReplyBrick(text=words[0], starts=brick.starts, needs=brick.needs,
                             family="verb" if brick.family == "verb" else "angabe")
    noun = brick.model_copy(update={
        "text": brick.text.split(maxsplit=1)[1], "family": "nomen", "starts": "", "needs": "", "order": "",
        "alternatives": swaps,
    })
    return [preposition, noun]


def _mark_infinitive_zu(bricks: list[tuple[ReplyBrick, str]]) -> list[tuple[ReplyBrick, str]]:
    """"zu" before an infinitive is part of the verb, not a preposition."""
    marked = list(bricks)
    for index, (brick, tail) in enumerate(marked[:-1]):
        if brick.text.casefold() == "zu" and (marked[index + 1][0].verb or _verb_word(marked[index + 1][0])):
            marked[index] = (brick.model_copy(update={"verb": "end", "family": "verb"}), tail)
    return marked


def _couple(bricks: list[tuple[ReplyBrick, str]]) -> list[tuple[ReplyBrick, str]]:
    """Split merged preposition phrases and give every preposition and its noun the same case."""
    split: list[tuple[ReplyBrick, str]] = []
    for brick, tail in bricks:
        parts = _split_preposition(brick)
        split.extend((part, "") for part in parts[:-1])
        split.append((parts[-1], tail))
    for index, (brick, tail) in enumerate(split[:-1]):
        noun, noun_tail = split[index + 1]
        if tail or not _is_preposition(brick) or noun.verb or noun.starts:
            continue
        case = _preposition_case(brick.text, noun, brick.needs)
        split[index] = (brick.model_copy(update={"needs": case}), tail)
        if case:
            split[index + 1] = (noun.model_copy(update={"fills": case, "family": "nomen"}), noun_tail)
    return split


def _family(brick: ReplyBrick) -> str:
    word = brick.text.casefold()
    if word == "sich":
        return "verb"
    if word in _INVERTING:
        return "konnektor"
    # A noun phrase has a capital noun, an article or is a pronoun: "gut" is none of these.
    if (brick.family == "nomen" and brick.text == word and word not in _REFLEXIVE_OR_PERSONAL | _LOWERCASE_NOUN_PHRASES
            and determiner_cases(_first_word(word)) is None):
        return "angabe"
    if brick.family in FAMILIES:
        return brick.family
    return "nomen" if brick.fills else "angabe"


def _order(brick: ReplyBrick, family: str) -> str | None:
    if family not in {"konnektor", "redemittel"}:
        return None
    known = _VERB_ORDER.get(brick.text.casefold()) if family == "konnektor" else None
    return known or (brick.order if brick.order in _ORDERS else None)


def _needs(brick: ReplyBrick, family: str, order: str | None) -> list[str]:
    if brick.text.casefold() in _REFLEXIVE_OR_PERSONAL:
        return []
    if family == "konnektor":
        return ["S"] if order == "end" else []
    if family == "angabe" and not _is_preposition(brick):
        return []
    if family == "nomen":
        return []
    return [case for case in dict.fromkeys(brick.needs) if case in "ADGS"]


def _options(brick: ReplyBrick, family: str, fills: str | None, order: str | None) -> list[SwapOption]:
    """The model's alternatives that German rules do not already rule out."""
    word = brick.text.casefold()
    if word in _REFLEXIVE_OR_PERSONAL or word == "zu" or _is_preposition(brick):
        return []
    options: list[SwapOption] = []
    seen = {word}
    for alternative in brick.alternatives:
        text = alternative.text.strip(" .,;:!?\"'„“”")
        key = text.casefold()
        if not _WORD.search(text) or len(text) > MAX_OPTION_CHARS or key in seen or _SENTENCE_END.search(text):
            continue
        cases = determiner_cases(_first_word(text))
        if fills and cases is not None and fills not in cases:
            continue
        # "denn" cannot stand in for "weil": it leaves the verb where it is.
        if family == "konnektor" and order and _VERB_ORDER.get(key, order) != order:
            continue
        seen.add(key)
        options.append(SwapOption(text=text, gloss=alternative.gloss[:120]))
    return options[:MAX_OPTIONS]


def _clauses(bricks: list[tuple[ReplyBrick, str]]) -> list[tuple[str, list[int]]]:
    clauses: list[tuple[str, list[int]]] = []
    for index, (brick, _) in enumerate(bricks):
        word = brick.text.casefold()
        starts = brick.starts if brick.starts in {"main", "sub", "question"} else ""
        subordinating = word in _ALWAYS_SUBORDINATING
        previous = clauses[-1][1] if clauses else []
        last = bricks[previous[-1]][0].text.casefold() if previous else ""
        if (starts or subordinating) and len(previous) == 1 and last in _COORDINATING:
            # "und weil …": the conjunction in position 0 belongs to the clause that follows it.
            clauses[-1] = ("sub" if subordinating else starts, [*previous, index])
            continue
        if starts == "sub" and last in _SUBORDINATING:
            # Marked one brick late: the Nebensatz starts with the connector before.
            if len(previous) > 1:
                clauses.append(("sub", [previous.pop()]))
            clauses[-1] = ("sub", [*clauses[-1][1], index])
            continue
        # "ohne dass" is one opening, not two clauses.
        forced = subordinating and starts != "sub" and not (len(previous) == 1 and last in _SUBORDINATING)
        if not clauses or starts or forced:
            clauses.append(("sub" if forced else starts or "main", []))
        clauses[-1][1].append(index)
    return clauses


def _verb_word(brick: ReplyBrick) -> bool:
    return (brick.family == "verb" and brick.text.casefold() not in _REFLEXIVE_OR_PERSONAL
            and brick.text.casefold() not in _PREPOSITIONS)


def _position_zero(rest: list[int], bricks: list[ReplyBrick]) -> list[int]:
    return [rest.pop(0)] if rest and bricks[rest[0]].text.casefold() in _COORDINATING else []


def _sub_fields(indexes: list[int], bricks: list[ReplyBrick]) -> dict[str, list[int]]:
    """Nebensatz: the word that opens it, the middle, and the whole verb at the end."""
    rest = list(indexes)
    p0 = _position_zero(rest, bricks)
    first = bricks[rest[0]] if rest else None
    opens = first and (first.family == "konnektor" or first.text.casefold() in _SUBORDINATING | _CLAUSE_OPENERS)
    lk = [rest.pop(0)] if opens else []
    cut = len(rest)
    while cut and (bricks[rest[cut - 1]].verb or _verb_word(bricks[rest[cut - 1]])):
        cut -= 1
    if cut == len(rest):
        raise SplitProblem("a Nebensatz must end with its verb")
    return {"p0": p0, "lk": lk, "mf": rest[:cut], "rk": rest[cut:]}


def _main_fields(indexes: list[int], bricks: list[ReplyBrick]) -> dict[str, list[int]]:
    """Hauptsatz or question: the finite verb splits Vorfeld from the rest; the last run of
    non-finite verb parts closes the Satzklammer."""
    rest = list(indexes)
    p0 = _position_zero(rest, bricks)
    finite = [position for position, index in enumerate(rest) if bricks[index].verb == "finite"]
    if len(finite) > 1:
        raise SplitProblem("every clause with its own conjugated verb must be marked with starts")
    if not finite:
        finite = [position for position, index in enumerate(rest) if _verb_word(bricks[index])][:1]
    if not finite:
        raise SplitProblem('mark the conjugated verb of every clause with "verb": "finite"')
    head, tail = rest[: finite[0]], rest[finite[0] + 1:]
    ends = [position for position, index in enumerate(tail) if bricks[index].verb == "end"]
    first = last = ends[-1] if ends else len(tail)
    while first - 1 in ends:
        first -= 1
    return {"p0": p0, "vf": head, "lk": [rest[finite[0]]], "mf": tail[:first],
            "rk": tail[first: last + 1], "nf": tail[last + 1:]}


def build_plates(sentence: str, reply: ReplySentence) -> Plates:
    """The plates of ``sentence`` from a reply's bricks; raises SplitProblem."""
    coupled = _couple(_merge_articles(_mark_infinitive_zu(_aligned(sentence, reply.bricks))))
    raw = [brick for brick, _ in coupled]
    bricks = []
    for brick, tail in coupled:
        family = _family(brick)
        fills = brick.fills if family == "nomen" and len(brick.fills) == 1 and brick.fills in _CASES else None
        order = _order(brick, family)
        bricks.append(SentenceBrick(
            text=brick.text, tail=tail, family=family, fills=fills, order=order,
            needs=_needs(brick, family, order), options=_options(brick, family, fills, order)))
    clauses = []
    previous = None
    for starts, indexes in _clauses(coupled):
        if starts == "sub":
            kind, fields = "sub", _sub_fields(indexes, raw)
        else:
            fields = _main_fields(indexes, raw)
            kind = "main" if fields["vf"] or previous == "sub" else "question"
        clauses.append(PlateClause(
            kind=kind, leads=kind == "main" and not fields.get("vf") and previous == "sub",
            fields={name: fields.get(name, []) for name in FIELDS}))
        previous = kind
    return Plates(gloss=reply.gloss[:400], bricks=bricks, clauses=clauses)


def well_punctuated(plates: Plates) -> bool:
    """Whether the sentence ends properly and has its commas between clauses."""
    if not _SENTENCE_END.search(plates.bricks[-1].tail):
        return False
    for before, after in zip(plates.clauses, plates.clauses[1:], strict=False):
        start = min(index for indexes in after.fields.values() for index in indexes)
        needed = "sub" in (before.kind, after.kind) or plates.bricks[start].text.casefold() in _COMMA_CONNECTORS
        if needed and not _CLAUSE_BREAK.search(plates.bricks[start - 1].tail):
            return False
    return True


def sentence_with(plates: Plates, index: int = -1, text: str = "") -> str:
    """The sentence, with one brick replaced if asked (capitalised where it opens a sentence)."""
    parts = []
    for position, brick in enumerate(plates.bricks):
        word = brick.text
        if position == index:
            opens = position == 0 or bool(_SENTENCE_END.search(plates.bricks[position - 1].tail))
            word = text[0].upper() + text[1:] if opens else text
        parts.append(word + brick.tail)
    return " ".join(parts)


def broken_sentence(plates: Plates) -> str:
    """A sentence that is certainly wrong, to test that a proofreader reads at all: the finite
    verb of a Hauptsatz moved to its end, otherwise the words backwards."""
    words = [brick.text for brick in plates.bricks]
    for clause in plates.clauses:
        fields = clause.fields
        after = fields["mf"] + fields["rk"] + fields["nf"]
        if clause.kind == "main" and fields["vf"] and after:
            indexes = [index for name in FIELDS for index in fields[name]]
            moved = [index for index in indexes if index not in fields["lk"]] + fields["lk"]
            start = indexes[0]
            words[start: start + len(indexes)] = [plates.bricks[index].text for index in moved]
            return " ".join(words)
    return " ".join(reversed(" ".join(words).split()))
