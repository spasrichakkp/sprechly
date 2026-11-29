"""The blind solver: a second model call answers the Teil without the key.

The solver lists, per item, every option a careful candidate could defend from the
material. A key is only trusted when that list is exactly the key: a second defensible
option (even a less precise one) makes the item ambiguous, another option alone means
it is mis-keyed, and an empty list means nothing fits.
"""

from pydantic import BaseModel, ValidationError

from app.core.config import settings
from app.models.mira import ExamLevel
from app.models.mock_exam import MockSection
from app.schemas.mock_exam import SolverReply
from app.services.llm.openrouter import parse_json_object
from app.services.mock_exam.calls import (
    MockExamError,
    attempt_model,
    complete,
    family_patterns,
    log_event,
)
from app.services.mock_exam.prompts import solver_message, solver_prompt
from app.services.mock_exam.scoring import answer_key
from app.services.mock_exam.views import solver_material

SOLVER_ATTEMPTS = 2
SOLVER_MAX_TOKENS = 4000
NOT_CHECKED = "Die Lösungen dieses Prüfungsteils konnten gerade nicht geprüft werden. Bitte versuche es noch einmal."


async def solve(section: MockSection, level: ExamLevel, content: BaseModel, api_key: str) -> dict[str, list[str]]:
    """The defensible options by item number (an empty list where none fits).

    An unreadable reply is asked again once; it never counts as disagreement, because
    repairing a Teil the solver did not actually read would only waste calls.
    """
    messages = [
        {"role": "system", "content": solver_prompt(section, level)},
        {"role": "user", "content": solver_message(solver_material(section, content, level))},
    ]
    for attempt in range(1, SOLVER_ATTEMPTS + 1):
        model = attempt_model(settings.MIRA_MOCK_EXAM_SOLVER_MODEL, attempt, SOLVER_ATTEMPTS)
        # Minimal reasoning from the start: the default solver (GLM) refuses requests without it,
        # and OpenRouter would then quietly answer from the fallback. The fallback never picks the
        # writer's model family (it would agree with itself), and the budget leaves room for its
        # reasoning (DeepSeek used 3,200 reasoning tokens and returned nothing within 1,500).
        reply = await complete(
            messages, api_key, model=model, max_tokens=SOLVER_MAX_TOKENS, reasoning=True,
            exclude=family_patterns(settings.MIRA_MOCK_EXAM_MODEL),
        )
        data = parse_json_object(reply) or {}
        if data and all(str(key).isdigit() for key in data):
            data = {"answers": data}  # some replies leave out the wrapper
        try:
            answers = SolverReply.model_validate(data).answers
        except ValidationError:
            log_event("mock_exam_solver_unreadable", section=section.value, attempt=attempt, reply=reply[:200])
            continue
        return {str(number).strip(): _letters(options) for number, options in answers.items()}
    raise MockExamError(NOT_CHECKED)


def _letters(options: list[str]) -> list[str]:
    """"d) App für …" → "d"; each letter once, in the solver's order."""
    letters = (str(option).strip().lower()[:1] for option in options)
    return list(dict.fromkeys(letter for letter in letters if letter and letter != "?"))


def disagreements(
    section: MockSection, content: BaseModel, solved: dict[str, list[str]]
) -> dict[str, tuple[str, list[str]]]:
    """Item number → (key, defensible options) for every item whose only defensible option is not the key."""
    return {
        number: (key, solved.get(number, []))
        for number, key in answer_key(section, content).items()
        if solved.get(number, []) != [key]
    }


def ambiguous(disagreed: dict[str, tuple[str, list[str]]]) -> list[str]:
    """Items where the key is defensible but so is another option."""
    return sorted(number for number, (key, options) in disagreed.items() if key in options and len(options) > 1)
