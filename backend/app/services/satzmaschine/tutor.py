"""KI-Tutor: three short points about the words a learner marked in one sentence."""

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import InvalidInputError
from app.schemas.satzmaschine import SatzExplainReply, SatzExplainResponse
from app.services.learner.api_keys import MISSING_KEY_MESSAGE, learner_openrouter_key
from app.services.llm.openrouter import complete_json, open_client, parse_json_object
from app.services.satzmaschine.analysis import UNAVAILABLE, log_event
from app.services.satzmaschine.prompt import tutor_message, tutor_prompt
from app.services.satzmaschine.sentences import selection_in_sentence

ATTEMPTS = 2
NO_ANSWER = "Mira konnte diese Auswahl gerade nicht erklären. Die Analyse oben bleibt gültig."


async def explain_selection(
    db: AsyncSession, user_id: int, sentence: str, selection: str, *, level: str, explanation_language: str
) -> SatzExplainResponse:
    if not selection_in_sentence(sentence, selection):
        raise InvalidInputError("Die markierten Wörter stehen so nicht in diesem Satz.")
    api_key = await learner_openrouter_key(db, user_id)
    await db.commit()  # end the read before the model call
    if not api_key:
        return SatzExplainResponse(error=MISSING_KEY_MESSAGE)

    messages = [
        {"role": "system", "content": tutor_prompt(level, explanation_language)},
        {"role": "user", "content": tutor_message(sentence, selection)},
    ]
    for attempt in range(1, ATTEMPTS + 1):
        try:
            async with open_client(45.0) as client:
                content = await complete_json(
                    client, model=settings.MIRA_SATZMASCHINE_MODEL, api_key=api_key, max_tokens=700, messages=messages
                )
        except Exception as err:  # provider or network
            log_event("satz_tutor_unavailable", error_type=type(err).__name__)
            return SatzExplainResponse(error=UNAVAILABLE)
        data = parse_json_object(content)
        try:
            reply = SatzExplainReply.model_validate(data or {})
        except ValidationError:
            log_event("satz_tutor_schema_mismatch", attempt=attempt)
            continue
        return SatzExplainResponse(points=reply.points)
    return SatzExplainResponse(error=NO_ANSWER)
