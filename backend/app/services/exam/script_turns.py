"""What a finished learner turn is, as far as the speaking course is concerned.

Only a turn that works on the task may move the course on. A greeting, a hearing check or
"what should I do?" gets an answer from Mira, and the step stays where it is.
"""

import re
from enum import StrEnum

HELP_MAX_WORDS = 25  # longer turns are part of a talk, even when they mention "nicht verstehen"


class TurnKind(StrEnum):
    CONTENT = "content"
    HELP = "help"  # greeting only, hearing check, did not understand, asks what the task is
    UNCLEAR = "unclear"  # nothing could be understood by speech recognition


_MARKERS = re.compile(r"</?[A-Z_]+>")
_GREETING = re.compile(
    r"^(?:(?:hallo|hi|hey|servus|moin|guten (?:tag|morgen|abend)|mira)\b[\s,.!?]*)+$", re.IGNORECASE
)
_HELP = re.compile(
    r"(?:k(?:ann|önn)\w* (?:du|sie) mich (?:\w+ )?hören|h(?:ör(?:st|en)) (?:du|sie) mich"
    r"|nicht (?:gut |ganz |richtig )?(?:versteh\w*|verstanden)|verstehe? (?:\w+ ){0,2}nicht"
    r"|was (?:soll|muss|kann) ich (?:\w+ )?(?:machen|tun|sagen)"
    r"|was (?:ist|war) (?:die|meine|unsere|das|mein|unser) (?:aufgabe|thema)"
    r"|welches thema (?:haben|soll)|worüber (?:soll|sprechen|reden|diskutieren)"
    r"|was haben wir (?:\w+ )?(?:diskutiert|besprochen|gesagt|gemacht)"
    r"|(?:kannst du|können sie) (?:\w+ ){0,4}wiederholen|^wie bitte\b|^noch ?(?:ein)?mal,? bitte"
    r"|can you hear me|i (?:do not|don'?t) understand|what (?:should|do) i (?:do|say))",
    re.IGNORECASE,
)
_DONE = re.compile(
    r"(?:ich bin (?:jetzt |damit )?fertig|das war'?s|das war (?:es|alles)"
    r"|das war (?:mein\w*) (?:vortrag|präsentation|beitrag)"
    r"|(?:vielen )?dank (?:für|fürs) (?:\w+ )?(?:zuhören|aufmerksamkeit))[\s.!]*$",
    re.IGNORECASE,
)


def spoken_text(text: str) -> str:
    """The turn without speech-recognition markers."""
    return _MARKERS.sub(" ", text).strip()


def turn_kind(text: str) -> TurnKind:
    words = spoken_text(text)
    if not words:
        return TurnKind.UNCLEAR
    if _GREETING.match(words) or (len(words.split()) <= HELP_MAX_WORDS and _HELP.search(words)):
        return TurnKind.HELP
    return TurnKind.CONTENT


def says_done(text: str) -> bool:
    """The learner says that their talk is over ("Das war mein Vortrag.")."""
    return bool(_DONE.search(spoken_text(text)))
