"""One model call per sentence: strict JSON, schema-checked, one retry with feedback."""

import json

from loguru import logger
from pydantic import ValidationError

from app.core.config import settings
from app.schemas.satzmaschine import SatzSentenceParse
from app.services.llm.openrouter import complete_json, open_client, parse_json_object
from app.services.satzmaschine.prompt import analysis_message, analysis_prompt
from app.services.satzmaschine.sentences import parse_problem

ATTEMPTS = 2
UNAVAILABLE = "Die Analyse ist gerade nicht erreichbar. Bitte versuche es gleich noch einmal."
UNCLEAR = "Dieser Satz konnte nicht sicher zerlegt werden."


class SatzAnalysisError(Exception):
    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


def log_event(event: str, **fields: object) -> None:
    logger.warning(json.dumps({"event": event, **fields}))


async def analyze_sentence(sentence: str, api_key: str, level: str, explanation_language: str) -> SatzSentenceParse:
    """The reading of one sentence; raises SatzAnalysisError when none can be trusted."""
    messages: list[dict[str, str]] = [
        {"role": "system", "content": analysis_prompt(level, explanation_language)},
        {"role": "user", "content": analysis_message(sentence)},
    ]
    for attempt in range(1, ATTEMPTS + 1):
        try:
            async with open_client(90.0) as client:
                content = await complete_json(
                    client,
                    model=settings.MIRA_SATZMASCHINE_MODEL,
                    api_key=api_key,
                    max_tokens=6000,
                    messages=messages,
                )
        except Exception as err:  # provider or network: the browser shows a retry hint
            log_event("satz_analysis_unavailable", error_type=type(err).__name__)
            raise SatzAnalysisError(UNAVAILABLE) from err
        data = parse_json_object(content)
        try:
            if data is None:
                raise ValueError("the reply was not one JSON object")
            parse = SatzSentenceParse.model_validate(data)
            problem = parse_problem(sentence, parse)
        except (ValidationError, ValueError) as err:
            problem = str(err).splitlines()[0][:300]
        if problem is None:
            return parse
        log_event("satz_analysis_schema_mismatch", attempt=attempt, problem=problem[:200])
        messages = [
            *messages[:2],
            {"role": "assistant", "content": content[:8000]},
            {"role": "user", "content": f"That JSON was rejected: {problem}. Return the corrected JSON for the same sentence."},
        ]
    raise SatzAnalysisError(UNCLEAR)
