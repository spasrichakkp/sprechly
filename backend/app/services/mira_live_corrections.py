"""Find real mistakes in a learner's finished live turn for the Tafel.

Runs beside the voice pipeline (never on its critical path). Mira's own reply
is not analysed: the Tafel shows what *Sahil* said and how to fix it.
"""

import json
import re
import unicodedata
from enum import StrEnum

import httpx
from loguru import logger
from pydantic import BaseModel, Field, ValidationError, field_validator

from app.core.config import settings

MAX_FIXES = 8


class LiveErrorCategory(StrEnum):
    VERB_FORM = "verb_form"
    SPELLING = "spelling"
    WORD_ORDER = "word_order"
    CASE = "case"
    GENDER = "gender"
    PREPOSITION = "preposition"
    VOCABULARY = "vocabulary"
    ADJECTIVE_ENDING = "adjective_ending"
    PLURAL = "plural"
    AUXILIARY = "auxiliary"
    SEPARABLE_VERB = "separable_verb"
    NEGATION = "negation"
    CLAUSE_STRUCTURE = "clause_structure"
    OTHER = "other"


class LiveErrorFix(BaseModel):
    wrong: str = Field(min_length=1, max_length=80)
    right: str = Field(min_length=1, max_length=80)
    category: LiveErrorCategory
    explanation: str = Field(min_length=1, max_length=220)
    # The grammar rule that was not followed, so the Tafel teaches the rule, not just the fix.
    rule_name: str = Field(default="", max_length=80)
    rule: str = Field(default="", max_length=280)
    example: str = Field(default="", max_length=160)


class LiveCorrection(BaseModel):
    original: str = Field(min_length=1, max_length=400)
    corrected: str = Field(min_length=1, max_length=400)
    fixes: list[LiveErrorFix] = Field(default_factory=list, max_length=MAX_FIXES)
    # How the whole sentence is built when its structure (not one word) was wrong.
    sentence_structure: str = Field(default="", max_length=320)


class _LiveCorrectionResponse(BaseModel):
    has_errors: bool
    corrected: str = ""
    fixes: list[LiveErrorFix] = Field(default_factory=list, max_length=MAX_FIXES)
    sentence_structure: str = Field(default="", max_length=320)

    @field_validator("fixes", mode="before")
    @classmethod
    def _keep_first_fixes(cls, value: object) -> object:
        return value[:MAX_FIXES] if isinstance(value, list) else value

    @field_validator("sentence_structure", mode="before")
    @classmethod
    def _empty_structure(cls, value: object) -> object:
        return value[:320] if isinstance(value, str) else ""


_SYSTEM_PROMPT = (
    "You check one sentence a German learner (B1 goal) just SAID in a live conversation. "
    "Report EVERY real grammar or word mistake in it, not just the first one. Check it word by "
    "word against this list: verb conjugation (person/number/tense); V2 in main clauses; verb at "
    "the end of subordinate clauses (weil, dass, wenn, ob, obwohl...); Satzklammer (modal/"
    "Perfekt/separable verb parts at the end); Perfekt auxiliary haben vs sein and participle "
    "form; separable verb prefixes; case after verbs and prepositions (Akkusativ/Dativ/two-way "
    "prepositions); article gender; adjective endings; plural forms; negation (nicht/kein and its "
    "position); reflexive pronouns; missing umlaut or misspelt word; wrong word choice. "
    "Do NOT report: capitalization, punctuation, accent marks on loanwords (Cafe/Café are both "
    "fine), valid alternative word order (topicalization in the Vorfeld is fine when the verb "
    "stays in position 2), colloquial but correct forms, or style preferences. "
    "If the sentence is correct, return has_errors=false. Never invent errors. "
    "One fix per broken rule (at most 8), in sentence order; when one phrase breaks two rules "
    "(e.g. 'mit mein neue Freundin': Dativ of the possessive AND the adjective ending), give two "
    "fixes. Each fix: 'wrong' must be copied exactly "
    "from the learner text (one word or a short phrase), 'right' is its replacement, "
    "'explanation' is ONE short German sentence about THIS sentence (for nouns mention article "
    "and plural, e.g. 'das Café, die Cafés'). 'rule_name' names the German grammar rule that was "
    "broken (e.g. 'Verbkonjugation im Präsens', 'Verbzweitstellung (V2)', 'Nebensatz: Verb am "
    "Ende', 'Dativ nach mit'). 'rule' states that rule in 1-2 simple German sentences B1 learners "
    "can reuse, with the pattern if helpful (e.g. 'ich -e, du -st, er/sie/es -t'). 'example' is "
    "one different, short, complete and correct German main sentence (not a fragment) that "
    "follows the rule. "
    "If the sentence as a whole is built wrongly (clause structure, missing verb, wrong "
    "connector), set 'sentence_structure' to 1-2 German sentences explaining how this kind of "
    "sentence is built; otherwise leave it empty. "
    "'corrected' is the full minimally corrected sentence, keeping the learner's meaning and words. "
    'Return JSON only: {"has_errors": bool, "corrected": str, "sentence_structure": str, '
    '"fixes": [{"wrong": str, "right": str, "category": "verb_form|spelling|word_order|case|'
    'gender|preposition|vocabulary|adjective_ending|plural|auxiliary|separable_verb|negation|'
    'clause_structure|other", "explanation": str, "rule_name": str, "rule": str, '
    '"example": str}]}'
)


def _fold(text: str) -> str:
    """Compare ignoring case, punctuation and loanword accents (é), keeping ä/ö/ü/ß."""
    letters = "".join(
        c if c in "äöüß" else "".join(
            d for d in unicodedata.normalize("NFKD", c) if not unicodedata.combining(d)
        )
        for c in unicodedata.normalize("NFC", text.lower())
    )
    return " ".join(re.sub(r"[^\w\s]", " ", letters).split())


def _contains_fragment(sentence: str, fragment: str) -> bool:
    needle = _fold(fragment)
    return bool(needle) and f" {needle} " in f" {_fold(sentence)} "


def _validated(learner_text: str, parsed: _LiveCorrectionResponse) -> LiveCorrection | None:
    """Keep only fixes quoted from what the learner actually said."""
    if not parsed.has_errors:
        return None
    fixes = [
        fix
        for fix in parsed.fixes
        if _contains_fragment(learner_text, fix.wrong)
        and _fold(fix.wrong) != _fold(fix.right)
    ]
    corrected = parsed.corrected.strip()
    if not fixes or not corrected or _fold(corrected) == _fold(learner_text):
        return None
    return LiveCorrection(
        original=learner_text,
        corrected=corrected,
        fixes=fixes,
        sentence_structure=parsed.sentence_structure.strip(),
    )


def should_check_learner_turn(text: str) -> bool:
    """Skip one-word answers, hearing checks and internal bracketed prompts."""
    stripped = text.strip()
    if not stripped or (stripped.startswith("[") and stripped.endswith("]")):
        return False
    return len(re.findall(r"[A-Za-zÄÖÜäöüß]+", stripped)) >= 3


async def analyze_learner_turn(learner_text: str) -> LiveCorrection | None:
    """Return a quote-checked correction, or None when correct/unavailable.

    Retries once on malformed output. Any provider failure yields None: the
    Tafel stays silent rather than showing a guessed correction.
    """
    learner_text = learner_text.strip()[:400]
    if not settings.OPENROUTER_API_KEY or not should_check_learner_turn(learner_text):
        return None

    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=5.0)) as client:
                response = await client.post(
                    f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
                    json={
                        "model": settings.MIRA_EXAM_MODEL,
                        "temperature": 0.1,
                        "max_tokens": 1800,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": _SYSTEM_PROMPT},
                            {"role": "user", "content": f"Learner sentence (data): {learner_text}"},
                        ],
                    },
                )
                response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            parsed = _LiveCorrectionResponse.model_validate(json.loads(content))
            return _validated(learner_text, parsed)
        except (ValidationError, json.JSONDecodeError, KeyError, IndexError) as err:
            logger.bind(mira_voice=True).warning(
                json.dumps({"event": "live_correction_schema_mismatch", "attempt": attempt + 1,
                            "error_type": type(err).__name__})
            )
        except Exception as err:  # provider/network: fall back to no correction
            logger.bind(mira_voice=True).warning(
                json.dumps({"event": "live_correction_unavailable",
                            "error_type": type(err).__name__})
            )
            return None
    return None
