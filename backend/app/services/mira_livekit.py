"""LiveKit integration for Mira AI German Teacher.

Provides a WebRTC-based real-time voice pipeline for Mira:
- LiveKit room token generation using livekit-api
- LiveKit WebRTC transport using Pipecat LiveKitTransport
- Local Silero VAD for accurate turn detection
- Deepgram Nova-3 German Speech-to-Text
- OpenRouter LLM with Mira German pedagogical prompts
- Microsoft Neural TTS (matching replay voice)
- Synchronized whiteboard actions and transcript dispatch over LiveKit data channel
"""

import asyncio
import datetime
import json
import time
from collections.abc import Callable
from typing import Any
from uuid import uuid4

from loguru import logger

from app.core.config import settings
from app.services.mira_pipecat import (
    TRANSCRIPTION_RETRY_MARKER,
    USER_SPEECH_TIMEOUTS,
    LearnerCorrectionRelay,
    MiraBoardActionFrame,
    MiraOpenRouterLLMService,
    MiraPedagogyProcessor,
    MiraTranscriptionQualityProcessor,
    MiraTranscriptionTurnStartStrategy,
    _create_mira_deepgram_stt,
    build_pipecat_context_messages,
    create_mira_tts,
)

try:
    from livekit import api as lk_api
    from pipecat.transports.livekit.transport import (
        LiveKitParams,
        LiveKitTransport,
    )
    LIVEKIT_AVAILABLE = True
except ImportError as err:
    logger.warning(f"[MiraLiveKit] LiveKit library not fully available: {err}")
    LIVEKIT_AVAILABLE = False


_livekit_session_states: dict[str, dict[str, Any]] = {}
_livekit_session_tasks: set[asyncio.Task[None]] = set()


def get_livekit_session_status(session_id: str) -> dict[str, str] | None:
    """Return the current worker state without exposing internal exception details."""
    state = _livekit_session_states.get(session_id)
    if state is None:
        return None
    return {"status": str(state["status"]), "message": str(state["message"])}


def start_livekit_session(session_id: str, session_kwargs: dict[str, Any]) -> None:
    """Retain the Pipecat worker and make startup failures observable to the UI."""
    now = time.time()
    for old_id, old_state in tuple(_livekit_session_states.items()):
        if now - float(old_state.get("created_at", now)) > 900:
            _livekit_session_states.pop(old_id, None)

    _livekit_session_states[session_id] = {
        "status": "starting",
        "message": "Mira verbindet sich mit dem LiveKit-Raum.",
        "created_at": now,
    }

    def set_status(status: str) -> None:
        messages = {
            "connected": "Mira ist mit dem LiveKit-Raum verbunden.",
            "ended": "Die LiveKit-Sitzung wurde beendet.",
        }
        _livekit_session_states[session_id] = {
            "status": status,
            "message": messages.get(status, "LiveKit-Sitzung wird gestartet."),
            "created_at": now,
        }

    async def supervise() -> None:
        try:
            await run_livekit_session(**session_kwargs, on_status=set_status)
        except asyncio.CancelledError:
            set_status("ended")
            raise
        except Exception:
            logger.exception(f"[MiraLiveKit] Agent worker failed (session_id={session_id})")
            _livekit_session_states[session_id] = {
                "status": "failed",
                "message": "Mira konnte dem LiveKit-Raum nicht beitreten. Bitte versuche es erneut.",
                "created_at": now,
            }
        else:
            state = _livekit_session_states.get(session_id, {})
            if state.get("status") == "starting":
                _livekit_session_states[session_id] = {
                    "status": "failed",
                    "message": "Miras LiveKit-Verbindung endete, bevor sie bereit war.",
                    "created_at": now,
                }
                logger.warning(
                    f"[MiraLiveKit] Agent ended before transport connected (session_id={session_id})"
                )
            elif state.get("status") == "connected":
                set_status("ended")

    task = asyncio.create_task(supervise(), name=f"mira-livekit-{session_id}")
    _livekit_session_tasks.add(task)
    task.add_done_callback(_livekit_session_tasks.discard)


def is_livekit_configured() -> bool:
    """Return True if LiveKit server URL and credentials are configured."""
    return bool(
        LIVEKIT_AVAILABLE
        and settings.LIVEKIT_URL
        and settings.LIVEKIT_API_KEY
        and settings.LIVEKIT_API_SECRET
    )


def generate_livekit_token(
    room_name: str,
    identity: str,
    name: str | None = None,
    can_publish: bool = True,
    can_subscribe: bool = True,
    ttl_seconds: int = 3600,
) -> str:
    """Generate a LiveKit JWT access token for a participant or bot."""
    if not LIVEKIT_AVAILABLE:
        raise RuntimeError("LiveKit SDK is not installed.")
    if not (settings.LIVEKIT_API_KEY and settings.LIVEKIT_API_SECRET):
        raise ValueError("LIVEKIT_API_KEY and LIVEKIT_API_SECRET must be set.")

    token = (
        lk_api.AccessToken(settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET)
        .with_identity(identity)
        .with_name(name or identity)
        .with_grants(
            lk_api.VideoGrants(
                room_join=True,
                room=room_name,
                can_publish=can_publish,
                can_subscribe=can_subscribe,
                can_update_own_metadata=True,
            )
        )
        .with_ttl(datetime.timedelta(seconds=ttl_seconds))
    )
    return token.to_jwt()


from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import (
    Frame,
    InterruptionFrame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMMessagesAppendFrame,
    LLMTextFrame,
    TTSTextFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContext,
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.services.openrouter.llm import OpenRouterLLMService
from pipecat.turns.user_stop.speech_timeout_user_turn_stop_strategy import (
    SpeechTimeoutUserTurnStopStrategy,
)
from pipecat.turns.user_turn_strategies import UserTurnStrategies


class LiveKitEventDispatcher(FrameProcessor):
    """Dispatches text transcripts, whiteboard items, and lifecycle markers

    over the LiveKit room data channel to connected participants.
    """

    def __init__(self, transport: Any, session_id: str):
        super().__init__()
        self.transport = transport
        self.session_id = session_id
        self.current_turn_id = 0
        self._response_text: dict[int, str] = {}

    async def broadcast_event(self, event: dict[str, Any]) -> None:
        """Send a JSON event string to participants in the LiveKit room."""
        try:
            raw = json.dumps(event, ensure_ascii=False)
            if hasattr(self.transport, "send_message"):
                await self.transport.send_message(raw)
        except Exception as err:
            logger.debug(f"[LiveKitEventDispatcher] Broadcast error: {err}")

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)

        if isinstance(frame, LLMFullResponseStartFrame):
            await self.broadcast_event({"type": "response_start", "turn_id": self.current_turn_id})
        elif isinstance(frame, LLMFullResponseEndFrame):
            await self.broadcast_event({"type": "response_done", "turn_id": self.current_turn_id})
        elif isinstance(frame, (LLMTextFrame, TTSTextFrame)):
            delta = frame.text or ""
            if delta:
                if isinstance(frame, TTSTextFrame):
                    self._response_text[self.current_turn_id] = (
                        self._response_text.get(self.current_turn_id, "") + delta + " "
                    )
                await self.broadcast_event(
                    {
                        "type": "transcript",
                        "delta": delta + (" " if isinstance(frame, TTSTextFrame) else ""),
                        "turn_id": self.current_turn_id,
                    }
                )
        elif isinstance(frame, MiraBoardActionFrame):
            await self.broadcast_event(
                {
                    "type": "board_action",
                    "action": frame.action,
                    "turn_id": frame.turn_id or self.current_turn_id,
                }
            )
        elif isinstance(frame, InterruptionFrame):
            await self.broadcast_event({"type": "interrupted", "turn_id": self.current_turn_id})

        await self.push_frame(frame, direction)


async def run_livekit_session(
    room_name: str,
    agent_token: str,
    instructions: str,
    scenario_id: str,
    user_id: int,
    pace: str = "balanced",
    on_board_action: Callable[[dict], Any] | None = None,
    on_transcript: Callable[[str, str], Any] | None = None,
    on_learner_correction: Callable[[dict[str, Any]], Any] | None = None,
    conversation_history: list[dict[str, str]] | None = None,
    resume_session: bool = False,
    initial_turn_id: int = 0,
    session_id: str | None = None,
    tts_voice: str | None = None,
    tts_rate: str = "+0%",
    tts_volume: str = "+25%",
    tts_pitch: str = "+0Hz",
    exam_topic: str | None = None,
    on_status: Callable[[str], None] | None = None,
) -> None:
    """Run an end-to-end LiveKit voice agent session inside a LiveKit room."""
    if not LIVEKIT_AVAILABLE:
        raise RuntimeError("LiveKit SDK is not installed.")

    session_id = session_id or uuid4().hex[:12]
    transcription_quality = MiraTranscriptionQualityProcessor(session_id)

    transport_params = LiveKitParams(
        audio_in_enabled=True,
        audio_out_enabled=True,
        audio_in_sample_rate=16000,
        audio_out_sample_rate=24000,
    )

    transport = LiveKitTransport(
        url=settings.LIVEKIT_URL,
        token=agent_token,
        room_name=room_name,
        params=transport_params,
    )

    @transport.event_handler("on_connected")
    async def on_transport_connected(_transport: Any) -> None:
        logger.info(
            f"[MiraLiveKit] Transport connected to room {room_name} (session_id={session_id})"
        )
        if on_status:
            on_status("connected")

    @transport.event_handler("on_first_participant_joined")
    async def on_first_participant_joined(_transport: Any, participant: Any) -> None:
        participant_identity = getattr(participant, "identity", participant)
        logger.info(
            f"[MiraLiveKit] Learner joined room {room_name} "
            f"(session_id={session_id}, participant={participant_identity})"
        )

    @transport.event_handler("on_disconnected")
    async def on_transport_disconnected(_transport: Any) -> None:
        logger.info(
            f"[MiraLiveKit] Transport disconnected from room {room_name} "
            f"(session_id={session_id})"
        )
        if on_status:
            on_status("ended")

    dispatcher = LiveKitEventDispatcher(transport=transport, session_id=session_id)
    learner_corrections = LearnerCorrectionRelay(
        session_id=session_id,
        send_event=dispatcher.broadcast_event,
        on_correction=on_learner_correction,
        enabled=exam_topic is None,
    )
    dispatcher.current_turn_id = initial_turn_id

    # Handle incoming data packets from user (e.g. typing turns, cancellation, pings)
    @transport.event_handler("on_data_received")
    async def _on_data(*args, **kwargs):
        try:
            data = None
            for a in args:
                if isinstance(a, (bytes, bytearray)):
                    data = bytes(a)
                    break
            if data is None and "data" in kwargs:
                raw = kwargs["data"]
                if isinstance(raw, (bytes, bytearray)):
                    data = bytes(raw)
            if not data:
                return

            msg = json.loads(data.decode("utf-8"))
            msg_type = msg.get("type")
            if msg_type == "ping":
                await dispatcher.broadcast_event({"type": "pong", "ping_id": msg.get("ping_id")})
            elif msg_type == "cancel":
                dispatcher.current_turn_id += 1
                await dispatcher.broadcast_event(
                    {"type": "turn_cancelled", "turn_id": dispatcher.current_turn_id}
                )
                await task.queue_frame(InterruptionFrame())
            elif msg_type in ("text", "user_transcript"):
                text = str(msg.get("text", "")).strip()
                if text:
                    dispatcher.current_turn_id += 1
                    await dispatcher.broadcast_event(
                        {
                            "type": "user_text_start",
                            "turn_id": dispatcher.current_turn_id,
                            "text": text,
                        }
                    )
                    if on_transcript:
                        await on_transcript("user", text)
                    learner_corrections.check(text, dispatcher.current_turn_id)
                    await task.queue_frame(
                        LLMMessagesAppendFrame(
                            messages=[{"role": "user", "content": text}],
                            run_llm=True,
                        )
                    )
        except Exception as parse_err:
            logger.debug(f"[MiraLiveKit] Failed to process incoming data: {parse_err}")

    # Silero VAD (16 kHz)
    vad_analyzer = SileroVADAnalyzer(
        sample_rate=16000,
        params=VADParams(
            confidence=0.5,
            start_secs=0.2,
            stop_secs=0.2,
            min_volume=0.35,
        ),
    )

    context = LLMContext(
        messages=build_pipecat_context_messages(
            instructions
            + (
                " If the latest user message is or contains "
                f"{TRANSCRIPTION_RETRY_MARKER}, say briefly in German that you could not hear "
                "the sentence clearly and ask Sahil to repeat it once. Do not guess the missing "
                "words, correct the sentence, or score it; resume the conversation after he repeats it."
            ),
            conversation_history=conversation_history,
            resume_session=resume_session,
        )
    )

    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(
            vad_analyzer=vad_analyzer,
            user_turn_strategies=UserTurnStrategies(
                start=[MiraTranscriptionTurnStartStrategy(use_interim=True)],
                stop=[
                    SpeechTimeoutUserTurnStopStrategy(
                        user_speech_timeout=USER_SPEECH_TIMEOUTS.get(
                            pace, USER_SPEECH_TIMEOUTS["balanced"]
                        ),
                    )
                ],
            ),
        ),
    )

    @user_aggregator.event_handler("on_user_turn_started")
    async def on_user_turn_started(_aggregator, _strategy):
        dispatcher.current_turn_id += 1
        await dispatcher.broadcast_event(
            {
                "type": "user_speech_start",
                "turn_id": dispatcher.current_turn_id,
            }
        )

    @user_aggregator.event_handler("on_user_turn_stopped")
    async def on_user_turn_stopped(_aggregator, _strategy, message):
        content = message.content or ""
        quality = transcription_quality.finish_turn()
        uncertain = quality["uncertain"] or TRANSCRIPTION_RETRY_MARKER in content

        if not uncertain and content.strip() and on_transcript:
            await on_transcript("user", content)
        if not uncertain:
            learner_corrections.check(content, dispatcher.current_turn_id)

        await dispatcher.broadcast_event(
            {
                "type": "user_speech_stop",
                "turn_id": dispatcher.current_turn_id,
                "text": "" if uncertain else content,
                "transcription_uncertain": uncertain,
                "transcription_confidence": quality["mean_confidence"],
                "response_expected": bool(content.strip()),
            }
        )

    # STT & LLM services
    stt = _create_mira_deepgram_stt(settings.DEEPGRAM_API_KEY, exam_topic)
    llm = MiraOpenRouterLLMService(
        api_key=settings.OPENROUTER_API_KEY,
        settings=OpenRouterLLMService.Settings(
            model=settings.MIRA_PIPECAT_MODEL,
            temperature=0.1,
            max_tokens=250,
        ),
    )

    # TTS stage matching the selected replay voice
    voice = tts_voice or settings.MIRA_PIPECAT_TTS_VOICE
    tts_stage = create_mira_tts(
        voice=voice, rate=tts_rate, volume=tts_volume, pitch=tts_pitch, session_id=session_id
    )

    pedagogy_processor = MiraPedagogyProcessor(
        user_id=user_id,
        scenario_id=scenario_id,
        on_board_action=on_board_action,
        emit_reply_notes=False,
    )

    pipeline_elements = [
        transport.input(),
        stt,
        transcription_quality,
        user_aggregator,
        llm,
        pedagogy_processor,
        *tts_stage,
        dispatcher,
        transport.output(),
        assistant_aggregator,
    ]

    pipeline = Pipeline(pipeline_elements)
    task = PipelineTask(pipeline, params=PipelineParams(allow_interruptions=True))
    runner = PipelineRunner()

    logger.info(
        f"[MiraLiveKit] Starting LiveKit session in room {room_name} (session_id={session_id})"
    )
    try:
        await runner.run(task)
    finally:
        learner_corrections.cancel()
    logger.info(f"[MiraLiveKit] Pipeline ended (session_id={session_id})")
    if on_status:
        on_status("ended")
