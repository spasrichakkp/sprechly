"""Satzmaschine: the X-ray reading of a German paragraph.

paragraph → sentences → chunks (grammatical building blocks in sentence order) → tokens,
in the JSON shape the browser reader (``frontend/js/satzmaschine``) draws. The word check
(tokens = the sentence's words, in order) is strict; labels are normalised leniently
(``"Akkusativ"`` → ``"AKK"``, unknown concepts dropped) rather than failing the parse.
"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

Case = Literal["NOM", "AKK", "DAT", "GEN", "NONE"]
WordClass = Literal["VERB", "NOUN", "PRON", "ART", "ADJ", "ADV", "PREP", "KONJ", "PART", "NUM", "OTHER"]
Tekamolo = Literal["T", "K", "M", "L", ""]
Concept = Literal[
    "PERFEKT", "PRAETERITUM", "PLUSQUAM", "FUTUR", "KONJUNKTIV2", "PASSIV", "MODALVERB",
    "TRENNBAR", "REFLEXIV", "NEBENSATZ", "RELATIV", "INFINITIV", "INVERSION", "WECHSEL",
    "ADJ_DEKL", "N_DEKL", "GENITIV", "PRAEP_VERB",
]

MAX_TEXT_CHARS = 120_000  # about 15,000 German words
MAX_TEXT_WORDS = 15_000
MAX_SENTENCES = 3_000
MAX_SENTENCE_CHARS = 1_000
MAX_BATCH = 50  # sentences per /analyze request (cached ones cost nothing)
MAX_FRESH_PER_BATCH = 8  # of those, at most this many may need a model call
MAX_SELECTION_CHARS = 300

_CASES: dict[str, str] = {
    "nom": "NOM", "nominativ": "NOM", "nominative": "NOM", "n": "NOM",
    "akk": "AKK", "acc": "AKK", "akkusativ": "AKK", "accusative": "AKK", "a": "AKK",
    "dat": "DAT", "dativ": "DAT", "dative": "DAT", "d": "DAT",
    "gen": "GEN", "genitiv": "GEN", "genitive": "GEN", "g": "GEN",
}
_WORD_CLASSES: dict[str, str] = {
    "verb": "VERB", "auxiliary": "VERB", "modal": "VERB", "noun": "NOUN", "nomen": "NOUN",
    "proper_noun": "NOUN", "name": "NOUN", "pronoun": "PRON", "pronomen": "PRON", "article": "ART",
    "artikel": "ART", "determiner": "ART", "adjective": "ADJ", "adjektiv": "ADJ", "adverb": "ADV",
    "preposition": "PREP", "präposition": "PREP", "conjunction": "KONJ", "konjunktion": "KONJ",
    "subjunktion": "KONJ", "particle": "PART", "partikel": "PART", "negation": "PART", "zu": "PART",
    "prefix": "VERB", "numeral": "NUM", "zahl": "NUM",
}
_TEKAMOLO: dict[str, str] = {
    "t": "T", "temporal": "T", "time": "T", "k": "K", "kausal": "K", "causal": "K",
    "m": "M", "modal": "M", "l": "L", "lokal": "L", "local": "L",
}


def _clean(value: object) -> str:
    return " ".join(value.split()) if isinstance(value, str) else ""


def _case(value: object) -> str:
    text = _clean(value).lower()
    return _CASES.get(text, "NONE")


def _word_class(value: object) -> str:
    text = _clean(value)
    upper = text.upper()
    if upper in WordClass.__args__:
        return upper
    return _WORD_CLASSES.get(text.lower().replace(" ", "_"), "OTHER")


class SatzToken(BaseModel):
    text: str = Field(min_length=1, max_length=40)
    translation: str = Field(default="", max_length=120)
    pos: WordClass = "OTHER"
    case: Case = "NONE"
    lemma: str = Field(default="", max_length=60)
    note: str = Field(default="", max_length=300)

    @field_validator("text", "translation", "lemma", "note", mode="before")
    @classmethod
    def _cleaned(cls, value: object) -> str:
        return _clean(value)

    @field_validator("pos", mode="before")
    @classmethod
    def _known_pos(cls, value: object) -> str:
        return _word_class(value)

    @field_validator("case", mode="before")
    @classmethod
    def _known_case(cls, value: object) -> str:
        return _case(value)


class SatzChunk(BaseModel):
    role: str = Field(default="Satzteil", max_length=80)
    translation: str = Field(default="", max_length=200)
    case: Case = "NONE"
    pos: WordClass = "OTHER"
    tekamolo: Tekamolo = ""
    note: str = Field(default="", max_length=500)
    tokens: list[SatzToken] = Field(min_length=1, max_length=30)

    @field_validator("translation", "note", mode="before")
    @classmethod
    def _cleaned(cls, value: object) -> str:
        return _clean(value)

    @field_validator("role", mode="before")
    @classmethod
    def _role(cls, value: object) -> str:
        return _clean(value) or "Satzteil"

    @field_validator("pos", mode="before")
    @classmethod
    def _known_pos(cls, value: object) -> str:
        return _word_class(value)

    @field_validator("case", mode="before")
    @classmethod
    def _known_case(cls, value: object) -> str:
        return _case(value)

    @field_validator("tekamolo", mode="before")
    @classmethod
    def _known_tekamolo(cls, value: object) -> str:
        return _TEKAMOLO.get(_clean(value).lower(), "")


class SatzSentenceParse(BaseModel):
    """What the model returns for one sentence (the server adds id, paragraph and text)."""

    translation: str = Field(default="", max_length=400)
    structure: str = Field(default="", max_length=120)
    verb_logic: str = Field(default="", max_length=700)
    concepts: list[Concept] = Field(default_factory=list, max_length=8)
    chunks: list[SatzChunk] = Field(min_length=1, max_length=40)

    @field_validator("translation", "structure", "verb_logic", mode="before")
    @classmethod
    def _cleaned(cls, value: object) -> str:
        return _clean(value)

    @field_validator("concepts", mode="before")
    @classmethod
    def _known_concepts(cls, value: object) -> list[str]:
        if not isinstance(value, list):
            return []
        known: list[str] = []
        for item in value:
            name = _clean(item).upper().replace("-", "_").replace(" ", "_")
            if name in Concept.__args__ and name not in known:
                known.append(name)
        return known[:8]


class SatzReading(BaseModel):
    """One analysed sentence: its reading, or an error the browser shows instead."""

    text: str
    translation: str = ""
    structure: str = ""
    verb_logic: str = ""
    concepts: list[Concept] = Field(default_factory=list)
    chunks: list[SatzChunk] = Field(default_factory=list)
    error: str | None = None


class SatzPrepareRequest(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT_CHARS)

    @field_validator("text", mode="before")
    @classmethod
    def _stripped(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class SatzPreparedSentence(BaseModel):
    """A sentence of the text before analysis: where it stands and whether it is cached."""

    id: str
    paragraph: int
    text: str
    cached: bool = False
    error: str | None = None  # set when the sentence cannot be analysed at all (too long)


class SatzPrepareResponse(BaseModel):
    text: str
    words: int
    sentences: list[SatzPreparedSentence]


class SatzAnalyzeRequest(BaseModel):
    sentences: list[str] = Field(min_length=1, max_length=MAX_BATCH)

    @field_validator("sentences", mode="before")
    @classmethod
    def _cleaned(cls, value: object) -> object:
        if not isinstance(value, list):
            return value
        return [" ".join(item.split()) if isinstance(item, str) else item for item in value]

    @field_validator("sentences")
    @classmethod
    def _sized(cls, value: list[str]) -> list[str]:
        for sentence in value:
            if not sentence or len(sentence) > MAX_SENTENCE_CHARS:
                raise ValueError(f"each sentence needs 1 to {MAX_SENTENCE_CHARS} characters")
        return value


class SatzAnalysisResponse(BaseModel):
    sentences: list[SatzReading]
    cached_sentences: int = 0
    key_missing: bool = False


class SatzExplainRequest(BaseModel):
    """KI-Tutor: explain the words the learner marked inside one sentence."""

    sentence: str = Field(min_length=1, max_length=MAX_SENTENCE_CHARS)
    selection: str = Field(min_length=1, max_length=MAX_SELECTION_CHARS)

    @field_validator("sentence", "selection", mode="before")
    @classmethod
    def _stripped(cls, value: object) -> object:
        return " ".join(value.split()) if isinstance(value, str) else value


class SatzExplainReply(BaseModel):
    """The model's answer: three short points (translation, case/ending logic, one rule)."""

    points: list[str] = Field(min_length=1, max_length=4)

    @field_validator("points", mode="before")
    @classmethod
    def _non_empty(cls, value: object) -> object:
        if not isinstance(value, list):
            return value
        return [_clean(point)[:400] for point in value if _clean(point)]


class SatzExplainResponse(BaseModel):
    points: list[str] = Field(default_factory=list)
    error: str | None = None
