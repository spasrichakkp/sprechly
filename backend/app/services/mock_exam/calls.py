"""The one OpenRouter call the Modelltest makes (generator, solver, evaluator) and its errors."""

import json

import httpx
from loguru import logger

from app.core.config import settings
from app.services.llm.openrouter import (
    ProviderReplyError,
    complete_json,
    is_free,
    model_chain,
    open_client,
)

UNAVAILABLE = "Die Prüfung kann gerade nicht erstellt werden. Bitte versuche es gleich noch einmal."
PROVIDER_ATTEMPTS = 2
UNCLEAR = "Dieser Prüfungsteil konnte nicht zuverlässig erstellt werden. Bitte versuche es noch einmal."


# The learner's OpenRouter account refuses paid calls: no retry helps until they act.
KEY_LIMIT = (
    "Das Ausgabenlimit deines OpenRouter-Schlüssels ist erreicht. Erhöhe es auf openrouter.ai "
    "unter Settings → API Keys, dann geht es weiter."
)
NO_CREDITS = "Dein OpenRouter-Guthaben ist aufgebraucht. Lade es auf openrouter.ai unter Credits auf, dann geht es weiter."
KEY_REJECTED = "OpenRouter nimmt deinen Schlüssel nicht an. Hinterlege unter Einstellungen → Dein Konto einen neuen."


class MockExamError(Exception):
    def __init__(self, detail: str, *, account: bool = False) -> None:
        super().__init__(detail)
        self.detail = detail
        self.account = account  # the learner's key or credit: shown as it is, never retried


def account_problem(err: Exception) -> str | None:
    """The German message for a refused key, an exhausted limit or no credit; None otherwise."""
    if not isinstance(err, httpx.HTTPStatusError):
        return None
    status, text = err.response.status_code, err.response.text.lower()
    if status == 401:
        return KEY_REJECTED
    if status == 402:
        return NO_CREDITS
    if status == 403 and "limit" in text:
        return KEY_LIMIT
    return None


def log_event(event: str, **fields: object) -> None:
    logger.warning(json.dumps({"event": event, **fields}))


def attempt_model(model: str, attempt: int, attempts: int) -> str:
    """When the chain starts with a free model: free for every attempt but the last, which goes
    straight to the cheap fallback (free models miss the telc format the same way twice). A chosen
    paid model keeps every attempt (the auto router is no better at the hardest Teile)."""
    free_first = is_free(model_chain(model)[0])
    return settings.MIRA_FALLBACK_MODEL if free_first and attempt == attempts and settings.MIRA_FALLBACK_MODEL else model


def family_patterns(model: str) -> tuple[str, ...]:
    """``vendor/*`` for each model of a chain (not the routers): what an independent checker avoids."""
    return tuple(sorted({f"{name.split('/')[0]}/*" for name in model_chain(model) if not name.startswith("openrouter/")}))


async def complete(
    messages: list[dict[str, str]],
    api_key: str,
    *,
    model: str,
    max_tokens: int,
    timeout: float = 120.0,
    reasoning: bool = False,
    exclude: tuple[str, ...] = (),
) -> str:
    """The model's JSON reply; a provider or network error becomes MockExamError(UNAVAILABLE).

    Free models fail now and then (upstream errors, empty replies): such a call is sent once
    more. Key and credit problems (401/402/403) and a reply over the deadline are not retried.
    """
    for attempt in range(1, PROVIDER_ATTEMPTS + 1):
        try:
            async with open_client(timeout) as client:
                return await complete_json(
                    client, model=model, api_key=api_key, max_tokens=max_tokens, messages=messages,
                    reasoning=reasoning, exclude=exclude,
                )
        except Exception as err:  # provider or network: the browser shows a retry hint
            status = err.response.status_code if isinstance(err, httpx.HTTPStatusError) else None
            log_event("mock_exam_unavailable", error_type=type(err).__name__, status=status, attempt=attempt,
                      error=str(err)[:200] if isinstance(err, ProviderReplyError) else None)
            # A timeout already cost the whole deadline: tell the learner instead of waiting again.
            if problem := account_problem(err):
                raise MockExamError(problem, account=True) from err
            if attempt == PROVIDER_ATTEMPTS or status in (401, 402, 403) or isinstance(err, TimeoutError):
                raise MockExamError(UNAVAILABLE) from err
    raise MockExamError(UNAVAILABLE)
