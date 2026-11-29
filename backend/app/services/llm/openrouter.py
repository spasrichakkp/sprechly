"""OpenRouter chat completions in JSON mode: the one place that talks HTTP to the model.

Typed replies, the exam evaluation, the Tafel analysis and the Satzmaschine all use it,
always with the key of the learner they serve (``services.learner.api_keys``); each keeps its
own retry policy (model fallback, schema retry, language rewrite). Requests are
deterministic (temperature 0.1), ask for a JSON object and switch hidden reasoning
off: with ``openrouter/auto`` a reasoning model could otherwise spend the whole token
budget thinking and return no JSON. Models without reasoning ignore the switch.

Every request names a chain of models (``model_chain``): free models first, then the
cheap ``openrouter/auto`` fallback, which OpenRouter tries in order on errors and rate
limits (its ``models`` routing). A paid model is only used when every free one fails.
"""

import asyncio
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

import httpx
from loguru import logger

from app.core.config import settings

NO_REASONING: Mapping[str, bool] = {"enabled": False}
# openrouter/auto sometimes picks a model whose reasoning cannot be switched off (HTTP 400
# "Reasoning is mandatory"): that request is sent once more with minimal hidden reasoning.
MINIMAL_REASONING: Mapping[str, Any] = {"effort": "low", "exclude": True}
TEMPERATURE = 0.1
_APP_HEADERS = {"HTTP-Referer": "http://localhost:8000", "X-Title": "Sprechly (Mira)"}
_FENCE = re.compile(r"^```[a-zA-Z]*\s*\n?|\n?```\s*$")
MAX_MODELS = 3  # OpenRouter refuses a longer "models" list
AUTO_ROUTER = "openrouter/auto"
FREE_ROUTER = "openrouter/free"  # OpenRouter picks a random free model for each request


class ProviderReplyError(ValueError):
    """OpenRouter answered, but with an error instead of a completion."""


def _names(value: str) -> list[str]:
    return [name.strip() for name in value.split(",") if name.strip()]


def is_free(model: str) -> bool:
    return model == FREE_ROUTER or model.endswith(":free")


def model_chain(model: str = "") -> list[str]:
    """The models to try in order: ``model`` (comma-separated) or the free models, then the fallback."""
    fallback = settings.MIRA_FALLBACK_MODEL.strip()
    chosen = [name for name in (_names(model) or _names(settings.MIRA_FREE_MODELS)) if name != fallback]
    chain = chosen[: MAX_MODELS - 1] + [fallback] if fallback else chosen[:MAX_MODELS]
    return chain or [AUTO_ROUTER]


def reasoning_chain(model: str = "") -> str:
    """The chain for a request that must allow reasoning: its paid models only (the chosen one
    and the fallback). A free model asked to reason thinks until max_tokens and says nothing."""
    paid = [name for name in model_chain(model) if not is_free(name)]
    return ",".join(paid) or model


def routing_fields(model: str = "", exclude: Sequence[str] = ()) -> dict[str, Any]:
    """``model``/``models`` (and the auto router's cost limits) for one request body; ``exclude``
    adds patterns the auto router must not pick (e.g. the writer's models for a checker)."""
    chain = model_chain(model)
    fields: dict[str, Any] = {"model": chain[0]}
    if len(chain) > 1:
        fields["models"] = chain
    if AUTO_ROUTER in chain:
        router: dict[str, Any] = {"id": "auto-router", "cost_tier": settings.MIRA_AUTO_ROUTER_COST_TIER}
        if excluded := [*_names(settings.MIRA_AUTO_ROUTER_EXCLUDED), *exclude]:
            router["excluded_models"] = excluded
        fields["plugins"] = [router]
    return fields


def open_client(timeout: float, connect: float = 5.0) -> httpx.AsyncClient:
    """An HTTP client for one or more model calls (``async with open_client(...)``)."""
    return httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=connect))


def json_mode_payload(
    model: str,
    messages: Sequence[Mapping[str, Any]],
    max_tokens: int | None = None,
    reasoning: Mapping[str, Any] = NO_REASONING,
    exclude: Sequence[str] = (),
) -> dict[str, Any]:
    payload: dict[str, Any] = {**routing_fields(model, exclude), "temperature": TEMPERATURE}
    if max_tokens is not None:
        payload["max_tokens"] = max_tokens
    payload["reasoning"] = dict(reasoning)
    payload["response_format"] = {"type": "json_object"}
    payload["messages"] = [dict(message) for message in messages]
    return payload


async def complete_json(
    client: httpx.AsyncClient,
    *,
    model: str,
    messages: Sequence[Mapping[str, Any]],
    api_key: str,
    max_tokens: int | None = None,
    reasoning: bool = False,
    exclude: Sequence[str] = (),
) -> str:
    """The model's reply text for a JSON-mode request.

    ``reasoning=True`` asks for minimal reasoning from the start, for a model that refuses
    requests without it (GLM): otherwise OpenRouter quietly answers from the next model in
    the chain. Only the paid models of the chain are asked (``reasoning_chain``).
    Raises on HTTP errors and on a malformed response envelope; callers decide
    whether to retry, try another model or fall back to their offline answer.
    """
    async def send(payload: dict[str, Any]) -> httpx.Response:
        # A hard deadline for the whole reply: while a model thinks, OpenRouter keeps the
        # connection alive, so httpx's read timeout alone never fires (seen: 315 s).
        request = client.post(
            f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                **_APP_HEADERS,
            },
            json=payload,
        )
        return await asyncio.wait_for(request, timeout=_deadline(client))

    budget = max(max_tokens or 0, 1500) if max_tokens is not None else None
    if reasoning:
        response = await send(json_mode_payload(reasoning_chain(model), messages, budget, MINIMAL_REASONING, exclude))
    else:
        response = await send(json_mode_payload(model, messages, max_tokens, exclude=exclude))
    if not reasoning and _reasoning_mandatory(response):
        # A paid model demanded reasoning (GLM always does); resending the free models with
        # reasoning on made them think until max_tokens and return nothing (5 min, then an error).
        retry_model = reasoning_chain(model)
        logger.warning(json.dumps({"event": "openrouter_reasoning_mandatory_retry", "model": retry_model}))
        response = await send(json_mode_payload(retry_model, messages, budget, MINIMAL_REASONING, exclude))
    response.raise_for_status()
    data = response.json()
    if not data.get("choices"):  # HTTP 200 with an upstream error in the body (common with free models)
        error = data.get("error") or {}
        raise ProviderReplyError(str(error.get("message") or "reply without choices")[:200])
    used = str(data.get("model") or "")
    chain = model_chain(model)
    from_free_router = FREE_ROUTER in chain[:-1] and used.endswith(":free")
    if not from_free_router and not any(used == name or used.startswith(f"{name}-") for name in chain[:-1]):
        # The fallback answered (a paid model when the chain starts with free ones): worth seeing.
        logger.info(json.dumps({"event": "openrouter_fallback_model", "chain": chain, "used": used}))
    content = data["choices"][0]["message"].get("content")
    if not content:  # a reasoning model can spend the whole budget thinking and say nothing
        raise ProviderReplyError(f"empty reply from {used or 'the model'}")
    return content


def _deadline(client: httpx.AsyncClient) -> float | None:
    timeout = getattr(client, "timeout", None)
    return timeout.read if isinstance(timeout, httpx.Timeout) else None


def _reasoning_mandatory(response: httpx.Response) -> bool:
    """OpenRouter refused the request without reasoning: HTTP 400, or HTTP 200 with the error in
    the body (seen when the chain reached a fallback model that needs reasoning)."""
    if response.status_code == 400:
        return "reasoning is mandatory" in response.text.lower()
    try:
        data = response.json()
    except ValueError:
        return False
    error = data.get("error") if isinstance(data, dict) and not data.get("choices") else None
    return isinstance(error, dict) and "reasoning is mandatory" in str(error.get("message", "")).lower()


def parse_json_object(text: str) -> dict[str, Any] | None:
    """A JSON object from a model reply (code fences or a sentence before it tolerated), or None."""
    try:
        cleaned = _FENCE.sub("", text.strip())
    except (TypeError, AttributeError):
        return None
    try:
        value = json.loads(cleaned)
    except ValueError:
        value = _last_object(cleaned)
    return value if isinstance(value, dict) else None


def _last_object(text: str) -> dict[str, Any] | None:
    """The last top-level JSON object in a reply that wraps it in prose."""
    decoder = json.JSONDecoder()
    found = None
    index = text.find("{")
    while index != -1:
        try:
            value, end = decoder.raw_decode(text, index)
        except ValueError:
            index = text.find("{", index + 1)
            continue
        if isinstance(value, dict):
            found = value
        index = text.find("{", end)
    return found
