"""Pipeline parts shared by Pipecat (WebSocket) and LiveKit (WebRTC) calls."""

from collections.abc import Awaitable, Callable
from types import MappingProxyType
from typing import Any

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContext,
    LLMUserAggregatorParams,
)
from pipecat.processors.frame_processor import FrameProcessor
from pipecat.services.openrouter.llm import OpenRouterLLMService
from pipecat.turns.user_turn_strategies import UserTurnStrategies

from app.core.config import settings
from app.services.live.pipecat import diagnostics
from app.services.live.pipecat.context import build_pipecat_context_messages
from app.services.live.pipecat.llm import OPENROUTER_NO_REASONING, MiraOpenRouterLLMService
from app.services.live.pipecat.round_end import MiraTurnStopStrategy
from app.services.live.pipecat.stt import (
    TRANSCRIPTION_RETRY_MARKER,
    UNSURE_END,
    UNSURE_START,
    VAD_STOP_SECS,
    MiraTranscriptionTurnStartStrategy,
)
from app.services.llm.openrouter import model_chain, routing_fields

# Pause allowance before a learner turn ends (plus VAD_STOP_SECS 0.6 s, so
# 1.2 / 2.0 / 3.0 s of silence in all): learners pause mid-sentence to find
# words, and B1/B2 answers (patient) are long.
USER_SPEECH_TIMEOUTS = MappingProxyType({"quick": 0.6, "balanced": 1.4, "patient": 2.4})

UNCLEAR_AUDIO_RULE = (
    " Speech recognition notes in the latest user message: "
    f"{TRANSCRIPTION_RETRY_MARKER} marks a part that could not be heard, and text between "
    f"{UNSURE_START} and {UNSURE_END} was heard unclearly and may contain recognition "
    "mistakes. Reply to what the learner clearly meant; never correct, quote or score "
    "unclear words. Never ask them to repeat a long answer because a few words were "
    "unclear. Only if you cannot understand the message at all, say briefly in German that "
    "you could not hear it clearly and ask them to repeat it once."
)

SendEvent = Callable[[dict[str, Any]], Awaitable[None]]


def silero_vad() -> SileroVADAnalyzer:
    """Local neural VAD for zero-cost speech detection (16 kHz)."""
    return SileroVADAnalyzer(
        sample_rate=16000,
        params=VADParams(
            confidence=0.5,
            start_secs=0.2,
            stop_secs=VAD_STOP_SECS,
            # Pipecat's default is 0.6. The previous 0.05 admitted very quiet
            # room noise as speech, which could trigger invented transcripts.
            min_volume=0.35,
        ),
    )


def call_context(
    instructions: str, conversation_history: list[dict[str, str]] | None, resume_session: bool
) -> LLMContext:
    """Initial context plus a bounded client transcript only when a socket resumes."""
    return LLMContext(
        messages=build_pipecat_context_messages(
            instructions + UNCLEAR_AUDIO_RULE,
            conversation_history=conversation_history,
            resume_session=resume_session,
        )
    )


def learner_turn_params(pace: str) -> LLMUserAggregatorParams:
    return LLMUserAggregatorParams(
        vad_analyzer=silero_vad(),
        user_turn_strategies=UserTurnStrategies(
            # VAD alone was cancelling Mira on short room-noise bursts.
            # Keep VAD for pause timing, but require STT words to start a turn.
            start=[MiraTranscriptionTurnStartStrategy(use_interim=True)],
            stop=[
                MiraTurnStopStrategy(
                    user_speech_timeout=USER_SPEECH_TIMEOUTS.get(
                        pace, USER_SPEECH_TIMEOUTS["balanced"]
                    ),
                )
            ],
        ),
    )


def mira_llm(api_key: str, max_tokens: int = 250) -> MiraOpenRouterLLMService:
    """Mira's reply model on the learner's own OpenRouter key."""
    return MiraOpenRouterLLMService(
        api_key=api_key,
        settings=OpenRouterLLMService.Settings(
            model=model_chain(settings.MIRA_PIPECAT_MODEL)[0],
            temperature=0.1,
            max_tokens=max_tokens,
            # Free models first, then the cheap fallback (OpenRouter tries them in order).
            extra={"extra_body": {**OPENROUTER_NO_REASONING, **routing_fields(settings.MIRA_PIPECAT_MODEL)}},
        ),
    )


def report_provider_errors(
    service: FrameProcessor,
    provider: str,
    *,
    session_id: str,
    send_event: SendEvent,
    turn_id: Callable[[], int],
) -> None:
    """Log a provider failure and tell the browser, which then reconnects the call."""

    @service.event_handler("on_error")
    async def on_service_error(_service, error) -> None:  # noqa: ANN001
        error_text = getattr(error, "error", str(error))
        diagnostics.log_event(
            "provider_error",
            session_id=session_id,
            provider=provider,
            error_type=type(error).__name__,
            error=str(error_text)[:400],
            turn_id=turn_id(),
            level="error",
        )
        try:
            await send_event(
                {
                    "type": "provider_error",
                    "provider": provider,
                    "message": "Die Sprachausgabe wurde unterbrochen. Mira stellt die Verbindung wieder her.",
                }
            )
        except Exception:
            pass
