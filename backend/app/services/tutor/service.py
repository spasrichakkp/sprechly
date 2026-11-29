"""Mira's typed replies: model reply first, the offline pedagogical engine as fallback.

``MiraPedagogicalService`` is the facade the routes use. The pieces live in their own
modules: the system prompt (``prompts``), the model reply mapping (``model_reply``),
the rule checks (``corrections``) and the offline engine (``offline_engine``).
"""

import json
from collections.abc import Mapping
from typing import Any

import httpx
from loguru import logger

from app.content.scenarios import CURATED_SCENARIOS, FREE_CONVERSATION_SCENARIO
from app.core.config import settings
from app.schemas.tutor import CorrectionItem, MiraTurnResponse
from app.services.learner.identity import LearnerIdentity, language_name
from app.services.learner.language_check import written_in
from app.services.llm.ollama import ollama_json
from app.services.llm.openrouter import complete_json, open_client
from app.services.tutor.corrections import detect_common_mistakes
from app.services.tutor.model_reply import lenient_json, turn_from_model
from app.services.tutor.offline_engine import offline_turn
from app.services.tutor.prompts import turn_system_prompt

_HISTORY_TURNS = 6


def custom_scenario(scenario: str, level: str) -> dict[str, Any]:
    """A scenario that is neither curated nor stored: the id describes the situation."""
    return {
        "id": scenario,
        "title": "Praxis-Situation",
        "category": "custom",
        "cefr_level": level,
        "role_description": f"Du bist eine empathische deutsche Lehrerin und Gesprächspartnerin in folgender Situation: {scenario}.",
        "goal": "Freie Konversation und gezieltes Sprachtraining.",
        "vocabulary_hints": [],
    }


class MiraPedagogicalService:
    """Core pedagogical engine managing Mira's character responses and learning loops."""

    def analyze_german_text(self, text: str, context: str = "") -> list[CorrectionItem]:
        """Detect common grammatical errors, case/gender confusion, and word order issues."""
        return detect_common_mistakes(text)

    async def generate_turn(
        self,
        user_text: str,
        mode: str = "conversation",
        scenario: str = "flat_hunting",
        scenario_details: Mapping[str, Any] | None = None,
        sahil_level: str = "B1",
        character_tone: str = "warm_demanding",
        explanation_language: str = "en",
        history: list[dict[str, str]] | None = None,
        learner_context: str | None = None,
        openrouter_api_key: str | None = None,
        openrouter_model: str | None = None,
        exam_level: str = "B1",
        learner: LearnerIdentity | None = None,
    ) -> MiraTurnResponse:
        """
        Generate Mira's teaching response matching CEFR level, correction mode, scenario, and personality.
        Attempts LLM generation if available; falls back cleanly to deterministic pedagogical rules.
        """
        corrections = self.analyze_german_text(user_text, context=scenario)
        learner = learner or LearnerIdentity()
        if scenario == FREE_CONVERSATION_SCENARIO["id"]:
            active_scenario = FREE_CONVERSATION_SCENARIO
        else:
            active_scenario = (
                scenario_details or CURATED_SCENARIOS.get(scenario) or custom_scenario(scenario, sahil_level)
            )

        if openrouter_api_key or settings.LLM_PROVIDER == "ollama":
            try:
                llm_res = await self._call_llm_turn(
                    user_text=user_text,
                    mode=mode,
                    scenario_info=active_scenario,
                    sahil_level=sahil_level,
                    character_tone=character_tone,
                    explanation_language=explanation_language,
                    corrections=corrections,
                    history=history,
                    learner_context=learner_context,
                    openrouter_api_key=openrouter_api_key,
                    openrouter_model=openrouter_model,
                    exam_level=exam_level,
                    learner=learner,
                )
                if llm_res:
                    return llm_res
            except Exception as err:
                logger.warning(f"LLM provider failed, falling back to deterministic engine: {err}")

        return self._generate_deterministic_turn(
            user_text=user_text,
            mode=mode,
            scenario_info=active_scenario,
            explanation_language=explanation_language,
            corrections=corrections,
            learner=learner,
        )

    def _generate_deterministic_turn(
        self,
        user_text: str,
        mode: str,
        scenario_info: Mapping[str, Any],
        explanation_language: str,
        corrections: list[CorrectionItem],
        learner: LearnerIdentity | None = None,
    ) -> MiraTurnResponse:
        return offline_turn(user_text, mode, scenario_info, explanation_language, corrections, learner)

    async def _call_llm_turn(
        self,
        user_text: str,
        mode: str,
        scenario_info: Mapping[str, Any],
        sahil_level: str,
        character_tone: str,
        explanation_language: str,
        corrections: list[CorrectionItem],
        history: list[dict[str, str]] | None,
        learner_context: str | None = None,
        openrouter_api_key: str | None = None,
        openrouter_model: str | None = None,
        exam_level: str = "B1",
        learner: LearnerIdentity | None = None,
    ) -> MiraTurnResponse | None:
        """Query configured LLM with strict temperature=0.1, custom scenario persona, and structured JSON output."""
        learner = learner or LearnerIdentity()
        system_prompt = turn_system_prompt(
            learner=learner,
            scenario_info=scenario_info,
            sahil_level=sahil_level,
            exam_level=exam_level,
            mode=mode,
            character_tone=character_tone,
            explanation_language=explanation_language,
            learner_context=learner_context,
        )
        messages = [
            {"role": "system", "content": system_prompt},
            *(history or [])[-_HISTORY_TURNS:],
            {"role": "user", "content": user_text},
        ]

        # Only the learner's own key (Settings → Dein Konto); without one: offline engine.
        api_key = openrouter_api_key
        if api_key:
            model = openrouter_model or settings.OPENROUTER_MODEL  # empty: free models, then the fallback
            try:
                async with open_client(15.0, connect=3.0) as client:
                    content = await complete_json(client, model=model, messages=messages, api_key=api_key)
                    parsed = lenient_json(content)
                    if parsed and not written_in(str(parsed.get("explanation_text") or ""), explanation_language):
                        parsed = await self._rewrite_explanation(
                            client, model, messages, content, explanation_language, api_key
                        ) or parsed
                if parsed and "german_text" in parsed:
                    return turn_from_model(parsed, mode, corrections, explanation_language)
            except Exception as e:
                logger.warning(f"OpenRouter call failed ({e}), falling back to deterministic engine")

        if settings.LLM_PROVIDER == "ollama":
            parsed = await ollama_json(messages)
            if parsed is not None:
                return MiraTurnResponse(**parsed)
        return None

    async def _rewrite_explanation(
        self,
        client: httpx.AsyncClient,
        model: str,
        messages: list[dict[str, Any]],
        content: str,
        explanation_language: str,
        api_key: str,
    ) -> dict[str, Any] | None:
        """With a German learner history, models sometimes explain in German although
        another language was chosen: ask once for a rewrite (None if it does not help)."""
        try:
            retried_content = await complete_json(
                client,
                model=model,
                api_key=api_key,
                messages=[
                    *messages,
                    {"role": "assistant", "content": content},
                    {
                        "role": "user",
                        "content": (
                            "Rewrite your JSON answer: 'explanation_text' must be written in "
                            f"{language_name(explanation_language)}, not German. Keep everything else."
                        ),
                    },
                ],
            )
            retried = lenient_json(retried_content)
        except Exception:
            retried = None
        fixed = bool(
            retried
            and "german_text" in retried
            and written_in(str(retried.get("explanation_text") or ""), explanation_language)
        )
        logger.info(json.dumps({"event": "mira_explanation_language_retry", "language": explanation_language, "fixed": fixed}))
        return retried if fixed else None

    def _safe_parse_json(self, raw: str) -> dict[str, Any] | None:
        return lenient_json(raw)


mira_service = MiraPedagogicalService()
