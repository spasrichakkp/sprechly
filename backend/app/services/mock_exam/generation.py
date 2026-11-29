"""Generate one telc Teil: strict JSON, schema + format checks, blind solver, shuffle.

1. The generator writes the Teil (temperature 0.1, JSON mode). A reply that does not
   validate or breaks the telc format is sent back with the problem (up to 3 attempts;
   the first ones on the free models, the last one on the cheap fallback model). A reply
   with the right format that only misses a length or style target is rewritten once and
   then taken: the writer tends to repeat the same text, and an error helps nobody.
2. A second call lists every defensible option per item without the key
   (``verification.solve``). Items where that list is not exactly the key (ambiguous or
   mis-keyed) go back to the generator once for repair and are solved again.
3. If a fresh Teil still has disagreements after the repair, the whole Teil is written
   once more, without the extra B2 traps (they make keys arguable); after that the learner
   gets a clear error instead of a doubtful key.
4. The order of headlines, ads, options and words is shuffled and the keys remapped, before
   the checks and the solver see it (Sprachbausteine arrive with the right word first).
"""

import random
import re
from datetime import date

from pydantic import BaseModel, ValidationError

from app.content.telc_written import GENERATION
from app.core.config import settings
from app.models.mira import ExamLevel
from app.models.mock_exam import MockSection
from app.schemas.mock_exam import SECTION_CONTENT
from app.services.llm.openrouter import parse_json_object
from app.services.mock_exam.answers import from_marked_gaps, letters_from_text, reply_problem
from app.services.mock_exam.calls import UNCLEAR, MockExamError, attempt_model, complete, log_event
from app.services.mock_exam.checks import content_problem
from app.services.mock_exam.prompts import generation_message, generation_prompt, repair_message
from app.services.mock_exam.shuffle import shuffled
from app.services.mock_exam.variety import PaperContext
from app.services.mock_exam.verification import ambiguous, disagreements, solve

ATTEMPTS = 3
QUALITY_ATTEMPTS = 2  # from this attempt on, a usable Teil is taken as it is
FRESH_TEILE = 2
MAX_TOKENS = 9000


_OWN_NUMBER = re.compile(r"^\s*\d{1,2}\s*[.):]\s+")


def _without_own_numbers(content: BaseModel) -> BaseModel:
    """The browser numbers items the telc way; drop a "11." the model put in front itself."""
    for field in ("situations", "statements", "questions", "texts"):
        for item in getattr(content, field, None) or []:
            for attr in ("text", "stem"):
                value = getattr(item, attr, None)
                if isinstance(value, str):
                    setattr(item, attr, _OWN_NUMBER.sub("", value, count=1))
    return content


async def _validated(
    section: MockSection,
    level: ExamLevel,
    messages: list[dict[str, str]],
    api_key: str,
    rng: random.Random,
    today: date,
) -> BaseModel:
    """The generator's reply as a checked content model; retried with feedback on any problem.
    A wrong format is never taken; a missed length or style target is after one rewrite."""
    schema = SECTION_CONTENT[section]
    usable: tuple[BaseModel, str] | None = None  # the latest usable Teil and the target it misses
    for attempt in range(1, ATTEMPTS + 1):
        model = attempt_model(settings.MIRA_MOCK_EXAM_MODEL, attempt, ATTEMPTS)
        content = await complete(messages, api_key, model=model, max_tokens=MAX_TOKENS)
        data = parse_json_object(content)
        parsed = None
        try:
            if data is None:
                raise ValueError("the reply was not one JSON object")
            parsed = shuffled(schema.model_validate(letters_from_text(section, from_marked_gaps(section, data))), rng)
            problem = content_problem(section, level, parsed, today.year)
        except (ValidationError, ValueError) as err:
            problem = reply_problem(err)
        if problem is None:
            return _without_own_numbers(parsed)
        log_event("mock_exam_format_mismatch", section=section.value, attempt=attempt, problem=problem[:200])
        if parsed is not None and content_problem(section, level, parsed, strict=False) is None:
            usable = parsed, problem
        if usable and attempt >= QUALITY_ATTEMPTS:
            break
        messages = [
            *messages[:2],
            {"role": "assistant", "content": content[:12000]},
            {"role": "user", "content": f"That JSON was rejected: {problem}. Return the corrected JSON."},
        ]
    if usable is None:
        raise MockExamError(UNCLEAR)
    log_event("mock_exam_accepted_below_target", section=section.value, problem=usable[1][:200])
    return _without_own_numbers(usable[0])


async def _verified(
    section: MockSection,
    level: ExamLevel,
    system: str,
    content: BaseModel,
    api_key: str,
    rng: random.Random,
    today: date,
) -> BaseModel | None:
    """The content once a blind solver agrees with every key (after at most one repair), else None."""
    for repair in (True, False):
        disagreed = disagreements(section, content, await solve(section, level, content, api_key))
        if not disagreed:
            return content
        unclear = ambiguous(disagreed)  # logged apart, to see how often ambiguity vs. a wrong key fails
        log_event(
            "mock_exam_key_disagreement", section=section.value, items=sorted(disagreed),
            ambiguous=unclear, wrong_key=sorted(set(disagreed) - set(unclear)), repair=repair,
        )
        if not repair:
            return None
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": repair_message(section, content.model_dump_json(), disagreed)},
        ]
        content = await _validated(section, level, messages, api_key, rng, today)
    return None


async def generate_section(
    section: MockSection,
    level: ExamLevel,
    theme: str,
    explanation_language: str,
    api_key: str,
    today: date,
    context: PaperContext | None = None,
    rng: random.Random | None = None,
) -> BaseModel:
    """A Teil that follows the telc format and whose keys a blind solver confirmed.

    ``today`` is the paper's date: the generator is told it, and plans or deadlines in a
    year before it are rejected (a 2026 paper once said "bis 2025"). ``context`` names what
    the paper's other Teile already use (people, towns, structures tested).
    """
    rng = rng or random.SystemRandom()
    no_match = rng.randint(*GENERATION[level][section]["no_match"]) if section is MockSection.LESEN_3 else 0
    for fresh in range(FRESH_TEILE):
        system = generation_prompt(
            section, level, theme, explanation_language, no_match, today, context, traps=fresh == 0
        )
        messages = [{"role": "system", "content": system}, {"role": "user", "content": generation_message(section)}]
        content = await _validated(section, level, messages, api_key, rng, today)
        if section is MockSection.SCHREIBEN:
            return content  # no key to verify
        confirmed = await _verified(section, level, system, content, api_key, rng, today)
        if confirmed is not None:
            return confirmed  # already shuffled
    raise MockExamError(UNCLEAR)
