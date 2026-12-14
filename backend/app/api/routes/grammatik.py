"""Grammar drill: bilingual explanations for wrong answers in the Grammatik section.

When a learner answers incorrectly the frontend calls POST /explain; the endpoint
uses the learner's stored explanation-language preference to generate a short rule
explanation in German plus a second explanation in the chosen language.
"""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.deps import CurrentLearner, DbSession, TeacherConfig
from app.services.learner.api_keys import MISSING_KEY_MESSAGE, learner_openrouter_key
from app.services.learner.identity import language_name, learner_identity
from app.services.llm.openrouter import complete_json, open_client, parse_json_object

router = APIRouter(prefix="/api/mira/grammatik", tags=["mira-grammatik"])

_TIMEOUT = 30.0
_MAX_TOKENS = 450
_ATTEMPTS = 2

_FALLBACK_DE = "Schau dir die Erklärung oben an – dort steht die Regel mit Beispielen."
_FALLBACK_NATIVE = "Review the topic explanation above – the rule is shown there with examples."


class GrammarExplainRequest(BaseModel):
    topic_name: str = Field(max_length=100)
    topic_level: str = Field(max_length=20)
    exercise_type: str = Field(max_length=20)
    prompt: str = Field(max_length=500)
    correct_answer: str = Field(max_length=200)
    user_answer: str = Field(max_length=200)


class GrammarExplainResponse(BaseModel):
    de: str
    native: str
    native_language_name: str
    explanation_language: str


def _messages(
    *,
    topic_name: str,
    topic_level: str,
    prompt: str,
    correct_answer: str,
    user_answer: str,
    native_language_name: str,
    bridge: str,
) -> list[dict]:
    system = (
        "You are Mira, a friendly German grammar teacher. "
        "When a learner makes a mistake you give a short, direct explanation with 2–3 examples. "
        "Respond with a valid JSON object only — no prose before or after it."
    )
    user = (
        f"The learner made a mistake.\n\n"
        f"**Grammar topic**: {topic_level} – {topic_name}\n"
        f"**Exercise**: {prompt}\n"
        f"**Correct answer**: {correct_answer}\n"
        f"**Learner's answer**: {user_answer}\n\n"
        f"Explain WHY the correct answer is right. Use 2–3 short example sentences. "
        f"Keep each explanation under 100 words.\n"
        f"For the {native_language_name} explanation: {bridge}\n\n"
        f'Respond ONLY with this JSON (no other text):\n'
        f'{{"de": "<Erklärung auf Deutsch mit 2–3 Beispielen>", '
        f'"native": "<explanation in {native_language_name} with 2–3 examples>"}}'
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


@router.post("/explain", response_model=GrammarExplainResponse)
async def grammar_explain(
    data: GrammarExplainRequest,
    db: DbSession,
    learner: CurrentLearner,
    cfg: TeacherConfig,
) -> GrammarExplainResponse:
    identity = learner_identity(learner)
    expl_lang = cfg.explanation_language or "en"
    native_name = language_name(expl_lang) if expl_lang != "de" else "Deutsch"
    bridge = identity.bridge_guidance()

    api_key = await learner_openrouter_key(db, learner.id)
    await db.commit()

    if not api_key:
        return GrammarExplainResponse(
            de=_FALLBACK_DE,
            native=MISSING_KEY_MESSAGE,
            native_language_name=native_name,
            explanation_language=expl_lang,
        )

    msgs = _messages(
        topic_name=data.topic_name,
        topic_level=data.topic_level,
        prompt=data.prompt,
        correct_answer=data.correct_answer,
        user_answer=data.user_answer,
        native_language_name=native_name,
        bridge=bridge,
    )

    for _ in range(_ATTEMPTS):
        try:
            async with open_client(_TIMEOUT) as client:
                content = await complete_json(
                    client, model="", api_key=api_key, max_tokens=_MAX_TOKENS, messages=msgs
                )
        except Exception:
            break
        result = parse_json_object(content)
        if result and isinstance(result.get("de"), str) and isinstance(result.get("native"), str):
            return GrammarExplainResponse(
                de=result["de"][:600],
                native=result["native"][:600],
                native_language_name=native_name,
                explanation_language=expl_lang,
            )

    return GrammarExplainResponse(
        de=_FALLBACK_DE,
        native=_FALLBACK_NATIVE,
        native_language_name=native_name,
        explanation_language=expl_lang,
    )
