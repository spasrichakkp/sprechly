"""Mira's live replies through OpenRouter, without hidden reasoning."""

import json
from typing import Any

from loguru import logger
from openai import AsyncStream, BadRequestError
from openai.types.chat import ChatCompletionChunk
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.services.openai.base_llm import OpenAILLMInvocationParams
from pipecat.services.openrouter.llm import OpenRouterLLMService

from app.core.config import settings
from app.services.llm.openrouter import reasoning_chain, routing_fields

# OpenRouter request option: no hidden "thinking" before the answer. With
# openrouter/auto, reasoning models otherwise spend the whole token budget on thinking
# and return nothing (empty live replies, no Tafel card) or start speaking ~2 s later.
# Models without reasoning ignore it.
OPENROUTER_NO_REASONING: dict[str, Any] = {"reasoning": {"enabled": False}}
# openrouter/auto sometimes picks a model whose reasoning cannot be switched off; OpenRouter
# then answers 400 "Reasoning is mandatory". That one request is retried with as little
# hidden reasoning as possible and room for it in the token budget.
OPENROUTER_MINIMAL_REASONING: dict[str, Any] = {"reasoning": {"effort": "low", "exclude": True}}
REASONING_RETRY_MAX_TOKENS = 1500


def reasoning_is_mandatory(error: Exception) -> bool:
    return "reasoning is mandatory" in str(error).lower()


class MiraOpenRouterLLMService(OpenRouterLLMService):
    """Bound provider stalls instead of leaving a live call silently waiting."""

    _minimal_reasoning = False

    def create_client(self, *args, **kwargs):
        return super().create_client(*args, **kwargs).with_options(timeout=15.0, max_retries=1)

    async def get_chat_completions(self, context: LLMContext) -> AsyncStream[ChatCompletionChunk]:
        try:
            return await super().get_chat_completions(context)
        except BadRequestError as error:
            if not reasoning_is_mandatory(error):
                raise
            logger.bind(mira_voice=True).warning(
                json.dumps({"event": "openrouter_reasoning_mandatory_retry", "model": self._settings.model})
            )
            self._minimal_reasoning = True
            try:
                return await super().get_chat_completions(context)
            finally:
                self._minimal_reasoning = False

    def build_chat_completion_params(self, params_from_context: OpenAILLMInvocationParams) -> dict:
        params = super().build_chat_completion_params(params_from_context)
        if self._minimal_reasoning:
            extra = dict(params.get("extra_body", {}))
            if (chain := reasoning_chain(settings.MIRA_PIPECAT_MODEL)) != settings.MIRA_PIPECAT_MODEL:
                # A paid model demanded reasoning: a free model with reasoning on would think
                # until max_tokens and say nothing, so only the paid models are asked again.
                routing = routing_fields(chain)
                params["model"] = routing.pop("model")
                extra.pop("models", None)
                extra.update(routing)
            params["extra_body"] = {**extra, **OPENROUTER_MINIMAL_REASONING}
            params["max_tokens"] = max(params.get("max_tokens") or 0, REASONING_RETRY_MAX_TOKENS)
        return params
