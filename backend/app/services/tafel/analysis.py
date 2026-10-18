"""Find real mistakes in a learner's finished turn for the Tafel.

Runs beside the voice pipeline (never on its critical path). Mira's own reply
is not analysed: the Tafel shows what *the learner* said and how to fix it.
"""

import json
import re
import unicodedata

from loguru import logger
from pydantic import BaseModel, Field, ValidationError, field_validator

from app.core.config import settings
from app.schemas.tafel import MAX_FIXES, LiveCorrection, LiveErrorFix
from app.services.llm.openrouter import complete_json, open_client

# The analyser checks at most this many characters at once (one Tafel card).
MAX_SENTENCE_CHARS = 400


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
    "You check one sentence a German learner (B1/B2 goal) just SAID in a live conversation. "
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
    "Ende', 'Dativ nach mit'). 'rule' states that rule in 1-2 simple German sentences B1/B2 learners "
    "can reuse, with the pattern if helpful (e.g. 'ich -e, du -st, er/sie/es -t'). 'example' is "
    "one different, short, complete and correct German main sentence (not a fragment) that "
    "follows the rule. "
    "If the sentence as a whole is built wrongly (clause structure, missing verb, wrong "
    "connector), set 'sentence_structure' to 1-2 German sentences explaining how this kind of "
    "sentence is built; otherwise leave it empty. "
    "'corrected' is the full minimally corrected sentence, keeping the learner's meaning and words. "
    "Category 'spelling' is only for letters inside a word (typo, missing umlaut, ß/ss); a wrong "
    "ending is never 'spelling': use adjective_ending, verb_form, case, gender or plural. "
    'Return JSON only: {"has_errors": bool, "corrected": str, "sentence_structure": str, '
    '"fixes": [{"wrong": str, "right": str, "category": "verb_form|spelling|word_order|case|'
    'gender|preposition|vocabulary|adjective_ending|plural|auxiliary|separable_verb|negation|'
    'clause_structure|other", "explanation": str, "rule_name": str, "rule": str, '
    '"example": str}]}'
)


def fold_text(text: str) -> str:
    """Compare ignoring case, punctuation and loanword accents (é), keeping ä/ö/ü/ß."""
    letters = "".join(
        c if c in "äöüß" else "".join(
            d for d in unicodedata.normalize("NFKD", c) if not unicodedata.combining(d)
        )
        for c in unicodedata.normalize("NFC", text.lower())
    )
    return " ".join(re.sub(r"[^\w\s]", " ", letters).split())


def _contains_fragment(sentence: str, fragment: str) -> bool:
    needle = fold_text(fragment)
    return bool(needle) and f" {needle} " in f" {fold_text(sentence)} "


def _validated(learner_text: str, parsed: _LiveCorrectionResponse) -> LiveCorrection | None:
    """Keep only fixes quoted from what the learner actually said."""
    if not parsed.has_errors:
        return None
    fixes = [
        fix
        for fix in parsed.fixes
        if _contains_fragment(learner_text, fix.wrong)
        and fold_text(fix.wrong) != fold_text(fix.right)
    ]
    corrected = parsed.corrected.strip()
    if not fixes or not corrected or fold_text(corrected) == fold_text(learner_text):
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


async def analyze_learner_turn(learner_text: str, api_key: str | None) -> LiveCorrection | None:
    """Return a quote-checked correction, or None when correct/unavailable.

    Retries once on malformed output. Any provider failure yields None: the
    Tafel stays silent rather than showing a guessed correction. ``api_key`` is the
    learner's own OpenRouter key; without one there is no check.
    """
    learner_text = learner_text.strip()[:MAX_SENTENCE_CHARS]
    if not api_key or not should_check_learner_turn(learner_text):
        return None

    for attempt in range(2):
        try:
            async with open_client(20.0) as client:
                content = await complete_json(
                    client,
                    model=settings.MIRA_TAFEL_MODEL,
                    api_key=api_key,
                    max_tokens=1800,
                    messages=[
                        {"role": "system", "content": _SYSTEM_PROMPT},
                        {"role": "user", "content": f"Learner sentence (data): {learner_text}"},
                    ],
                )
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
