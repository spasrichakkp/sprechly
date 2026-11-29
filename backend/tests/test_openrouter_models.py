"""Every OpenRouter call tries free models first and falls back to the cheap auto router."""

import pytest

from app.core.config import Settings, settings
from app.services.llm import openrouter
from app.services.llm.openrouter import (
    ProviderReplyError,
    complete_json,
    is_free,
    json_mode_payload,
    model_chain,
    reasoning_chain,
    routing_fields,
)

OPENROUTER_MODEL_SETTINGS = (
    "OPENROUTER_MODEL",
    "MIRA_EXAM_MODEL",
    "MIRA_TAFEL_MODEL",
    "MIRA_SATZMASCHINE_MODEL",
    "MIRA_MOCK_EXAM_MODEL",
    "MIRA_MOCK_EXAM_SOLVER_MODEL",
    "MIRA_PIPECAT_MODEL",
)


def _defaults(monkeypatch) -> None:
    for name in ("MIRA_FREE_MODELS", "MIRA_FALLBACK_MODEL", "MIRA_AUTO_ROUTER_COST_TIER", "MIRA_AUTO_ROUTER_EXCLUDED"):
        monkeypatch.setattr(settings, name, Settings.model_fields[name].default)


PAID_BY_CHOICE = ("MIRA_MOCK_EXAM_MODEL", "MIRA_MOCK_EXAM_SOLVER_MODEL")  # Sahil's choice, 2026-10-17


def test_defaults_are_free_models_and_never_anthropic_or_openai():
    for name in (*OPENROUTER_MODEL_SETTINGS, "MIRA_FREE_MODELS"):
        default = Settings.model_fields[name].default
        models = [model.strip() for model in default.split(",") if model.strip()]
        assert not any(model.startswith(("anthropic/", "openai/")) for model in models), name
        if name not in PAID_BY_CHOICE:
            assert all(is_free(model) for model in models), name
    writer, solver = (Settings.model_fields[name].default for name in PAID_BY_CHOICE)
    assert writer != solver  # the blind solver must not be the writer
    assert Settings.model_fields["MIRA_FALLBACK_MODEL"].default == "openrouter/auto"


def test_free_models_come_first_then_the_cheap_auto_router(monkeypatch):
    _defaults(monkeypatch)
    chain = model_chain("")
    assert len(chain) == 3  # OpenRouter's limit for "models"
    assert chain[0].endswith(":free") and chain[1] == "openrouter/free"
    assert chain[-1] == "openrouter/auto"

    fields = routing_fields("")
    assert fields["model"] == chain[0]
    assert fields["models"] == chain
    assert fields["plugins"] == [
        {"id": "auto-router", "cost_tier": "low", "excluded_models": ["anthropic/*", "openai/*"]}
    ]


def test_a_feature_list_is_trimmed_to_three_models_and_keeps_the_fallback_last(monkeypatch):
    _defaults(monkeypatch)
    chain = model_chain("a/one:free, b/two:free, c/three:free, openrouter/auto")
    assert chain == ["a/one:free", "b/two:free", "openrouter/auto"]
    assert model_chain("openrouter/auto") == ["openrouter/auto"]


def test_without_a_fallback_only_free_models_are_sent(monkeypatch):
    _defaults(monkeypatch)
    monkeypatch.setattr(settings, "MIRA_FALLBACK_MODEL", "")
    payload = json_mode_payload("", [{"role": "user", "content": "Hallo"}], max_tokens=10)
    assert all(is_free(model) for model in payload["models"])
    assert "plugins" not in payload
    assert payload["temperature"] == 0.1
    assert payload["reasoning"] == {"enabled": False}
    assert payload["response_format"] == {"type": "json_object"}


def test_live_calls_send_the_same_chain(monkeypatch):
    _defaults(monkeypatch)
    monkeypatch.setattr(settings, "MIRA_PIPECAT_MODEL", "")
    from app.services.live.pipecat.components import mira_llm

    llm = mira_llm("test-key")
    body = llm._settings.extra["extra_body"]
    assert llm._settings.model == model_chain("")[0]
    assert body["models"] == model_chain("")
    assert body["reasoning"] == {"enabled": False}
    assert body["plugins"][0]["cost_tier"] == "low"


def test_the_last_modelltest_attempt_uses_the_fallback_alone(monkeypatch):
    from app.services.mock_exam.calls import attempt_model

    _defaults(monkeypatch)
    assert attempt_model("", 1, 3) == ""  # free chain
    assert attempt_model("", 3, 3) == "openrouter/auto"
    monkeypatch.setattr(settings, "MIRA_FALLBACK_MODEL", "")
    assert attempt_model("", 3, 3) == ""  # free models only: never a paid model
    monkeypatch.setattr(settings, "MIRA_FALLBACK_MODEL", "openrouter/auto")
    # A chosen paid writer keeps the hardest Teile: the auto router would pick some other model.
    assert attempt_model("deepseek/deepseek-v4.1-flash", 3, 3) == "deepseek/deepseek-v4.1-flash"


def test_the_checker_fallback_never_picks_the_writers_family(monkeypatch):
    from app.services.mock_exam.calls import family_patterns

    _defaults(monkeypatch)
    assert family_patterns("deepseek/deepseek-v4.1-flash") == ("deepseek/*",)
    fields = routing_fields("z-ai/glm-5.3-flash", family_patterns("deepseek/deepseek-v4.1-flash"))
    assert fields["models"] == ["z-ai/glm-5.3-flash", "openrouter/auto"]
    assert fields["plugins"][0]["excluded_models"] == ["anthropic/*", "openai/*", "deepseek/*"]


class _Reply:
    def __init__(self, status: int, body: dict) -> None:
        import json

        self.status_code, self._body, self.text = status, body, json.dumps(body)

    def json(self) -> dict:
        return self._body

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise AssertionError(self.status_code)


class _Client:
    def __init__(self, replies: list[_Reply]) -> None:
        self.replies, self.sent = replies, []

    async def post(self, url, headers=None, json=None):  # noqa: A002
        self.sent.append(json)
        return self.replies.pop(0)


@pytest.mark.asyncio
async def test_reasoning_refusal_inside_a_200_reply_is_retried_with_minimal_reasoning(monkeypatch):
    _defaults(monkeypatch)
    refusal = {"error": {"message": "Reasoning is mandatory for this endpoint and cannot be disabled.", "code": 400}}
    answer = {"model": "z-ai/glm-5.3-flash", "choices": [{"message": {"content": "{}"}}]}
    client = _Client([_Reply(200, refusal), _Reply(200, answer)])
    assert await complete_json(client, model="", messages=[], api_key="k", max_tokens=100) == "{}"
    assert client.sent[0]["reasoning"] == {"enabled": False}
    assert client.sent[1]["reasoning"] == {"effort": "low", "exclude": True}
    # Only the fallback gets reasoning: a free model with reasoning on thought for 315 s and said nothing.
    assert client.sent[1]["model"] == "openrouter/auto"
    assert "models" not in client.sent[1]
    assert client.sent[1]["plugins"][0]["excluded_models"] == ["anthropic/*", "openai/*"]


@pytest.mark.asyncio
async def test_a_reply_over_the_deadline_is_cut_off(monkeypatch):
    import asyncio

    import httpx

    _defaults(monkeypatch)

    class SlowClient:
        timeout = httpx.Timeout(0.05)

        async def post(self, url, headers=None, json=None):  # noqa: A002
            await asyncio.sleep(5)  # OpenRouter keeps the connection alive while a model thinks

    with pytest.raises(TimeoutError):
        await complete_json(SlowClient(), model="", messages=[], api_key="k")


@pytest.mark.asyncio
async def test_a_modelltest_call_over_the_deadline_is_not_sent_again(monkeypatch):
    from app.services.mock_exam import calls

    attempts = []

    async def slow(client, **kwargs):
        attempts.append(1)
        raise TimeoutError

    monkeypatch.setattr(calls, "complete_json", slow)
    with pytest.raises(calls.MockExamError):
        await calls.complete([], "k", model="", max_tokens=10)
    assert attempts == [1]


def test_the_live_reasoning_retry_goes_to_the_fallback_only(monkeypatch):
    _defaults(monkeypatch)
    monkeypatch.setattr(settings, "MIRA_PIPECAT_MODEL", "")
    from app.services.live.pipecat.components import mira_llm

    llm = mira_llm("test-key")
    params = llm.build_chat_completion_params({"messages": []})
    assert params["extra_body"]["models"] == model_chain("")
    llm._minimal_reasoning = True
    params = llm.build_chat_completion_params({"messages": []})
    assert params["model"] == "openrouter/auto"
    assert "models" not in params["extra_body"]
    assert params["extra_body"]["reasoning"] == {"effort": "low", "exclude": True}


@pytest.mark.asyncio
async def test_a_chosen_paid_model_that_must_reason_is_retried_not_skipped(monkeypatch):
    _defaults(monkeypatch)
    refusal = {"error": {"message": "Reasoning is mandatory for this endpoint and cannot be disabled.", "code": 400}}
    answer = {"model": "z-ai/glm-5.3-flash", "choices": [{"message": {"content": "{}"}}]}
    client = _Client([_Reply(400, refusal), _Reply(200, answer)])
    assert await complete_json(client, model="z-ai/glm-5.3-flash", messages=[], api_key="k") == "{}"
    assert client.sent[1]["models"] == ["z-ai/glm-5.3-flash", "openrouter/auto"]
    assert client.sent[1]["reasoning"] == {"effort": "low", "exclude": True}
    assert reasoning_chain("") == "openrouter/auto"  # free models are never asked to reason


@pytest.mark.asyncio
async def test_a_reply_without_choices_is_a_provider_error(monkeypatch):
    _defaults(monkeypatch)
    client = _Client([_Reply(200, {"error": {"message": "Upstream error", "code": 502}})])
    with pytest.raises(ProviderReplyError, match="Upstream error"):
        await complete_json(client, model="", messages=[], api_key="k")


@pytest.mark.asyncio
async def test_modelltest_calls_retry_a_flaky_provider_once_but_not_a_credit_error(monkeypatch):
    import httpx

    from app.services.mock_exam import calls

    attempts = []

    async def flaky(client, **kwargs):
        attempts.append(kwargs["model"])
        if len(attempts) == 1:
            raise ProviderReplyError("Upstream error")
        return "{}"

    monkeypatch.setattr(calls, "complete_json", flaky)
    assert await calls.complete([], "k", model="", max_tokens=10) == "{}"
    assert len(attempts) == 2

    async def no_credit(client, **kwargs):
        attempts.append(kwargs["model"])
        request = httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")
        raise httpx.HTTPStatusError("402", request=request, response=httpx.Response(402, request=request))

    attempts.clear()
    monkeypatch.setattr(calls, "complete_json", no_credit)
    with pytest.raises(calls.MockExamError):
        await calls.complete([], "k", model="", max_tokens=10)
    assert len(attempts) == 1


@pytest.mark.asyncio
async def test_the_solver_asks_for_minimal_reasoning_from_the_start(monkeypatch):
    """GLM refuses requests without reasoning; OpenRouter then quietly answered from the fallback
    (it picked the writer's model). Free models are never asked to reason."""
    _defaults(monkeypatch)
    answer = {"model": "z-ai/glm-5.3-flash", "choices": [{"message": {"content": "{}"}}]}
    client = _Client([_Reply(200, answer), _Reply(200, answer)])
    await complete_json(client, model="z-ai/glm-5.3-flash", messages=[], api_key="k", max_tokens=1200, reasoning=True)
    assert len(client.sent) == 1
    assert client.sent[0]["model"] == "z-ai/glm-5.3-flash"
    assert client.sent[0]["reasoning"] == {"effort": "low", "exclude": True}
    assert client.sent[0]["max_tokens"] == 1500
    await complete_json(client, model="", messages=[], api_key="k", reasoning=True)
    assert client.sent[1]["model"] == "openrouter/auto" and "models" not in client.sent[1]


@pytest.mark.asyncio
async def test_an_exhausted_key_limit_is_said_plainly_and_not_retried(monkeypatch):
    import httpx

    from app.services.mock_exam import calls

    attempts = []

    async def limited(client, **kwargs):
        attempts.append(1)
        request = httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")
        body = {"error": {"message": "Key limit exceeded (total limit). $5.20 of $5.20 used; does not reset.", "code": 403}}
        raise httpx.HTTPStatusError("403", request=request, response=httpx.Response(403, request=request, json=body))

    monkeypatch.setattr(calls, "complete_json", limited)
    with pytest.raises(calls.MockExamError) as caught:
        await calls.complete([], "k", model="", max_tokens=10)
    assert caught.value.account and caught.value.detail == calls.KEY_LIMIT
    assert attempts == [1]


def test_the_free_router_counts_as_a_free_model(monkeypatch):
    from app.services.mock_exam.calls import attempt_model

    _defaults(monkeypatch)
    # Never asked to reason: a free model with reasoning on thinks until max_tokens.
    assert reasoning_chain("") == "openrouter/auto"
    assert attempt_model("openrouter/free", 3, 3) == "openrouter/auto"  # last attempt on the fallback


@pytest.mark.asyncio
@pytest.mark.parametrize(("used", "logged"), [("some/model:free", False), ("z-ai/glm-5.3-flash", True)])
async def test_only_a_paid_model_is_logged_as_the_fallback(monkeypatch, used, logged):
    _defaults(monkeypatch)
    events = []
    monkeypatch.setattr(openrouter.logger, "info", events.append)
    client = _Client([_Reply(200, {"model": used, "choices": [{"message": {"content": "{}"}}]})])
    await complete_json(client, model="", messages=[], api_key="k")
    assert any("openrouter_fallback_model" in event for event in events) is logged
