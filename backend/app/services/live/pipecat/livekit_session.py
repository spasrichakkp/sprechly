"""One LiveKit call: Mira's Pipecat pipeline (STT → LLM → TTS) inside a LiveKit room."""

import asyncio
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from loguru import logger
from pipecat.frames.frames import InterruptionFrame, LLMMessagesAppendFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair

from app.core.config import settings
from app.services.bausteine.voice import BrickGoalRelay
from app.services.learner.identity import DEFAULT_LEARNER_NAME
from app.services.live.pipecat.board import MiraPedagogyProcessor
from app.services.live.pipecat.components import call_context, learner_turn_params, mira_llm
from app.services.live.pipecat.corrections import LearnerCorrectionRelay, last_reply
from app.services.live.pipecat.limits import LiveCallLimits
from app.services.live.pipecat.livekit_events import LiveKitEventDispatcher
from app.services.live.pipecat.stt import (
    MiraTranscriptionQualityProcessor,
    _create_mira_deepgram_stt,
    learner_turn_text,
)
from app.services.live.pipecat.tts import create_mira_tts

try:
    from pipecat.transports.livekit.transport import LiveKitParams, LiveKitTransport
except ImportError:  # the LiveKit SDK is optional; app.services.live.livekit reports it
    LiveKitParams = LiveKitTransport = None


@dataclass(frozen=True, slots=True)
class LiveKitCallOptions:
    """What the browser asked for when it started the LiveKit call."""

    room_name: str
    agent_token: str
    instructions: str
    scenario_id: str
    user_id: int
    pace: str
    conversation_history: list[dict[str, str]] | None
    resume_session: bool
    initial_turn_id: int
    tts_voice: str | None
    tts_rate: str
    tts_volume: str
    tts_pitch: str
    exam_topic: str | None
    learner_name: str
    openrouter_key: str = field(default="", repr=False)
    exam_level: str = "B1"


def _data_payload(args: tuple[Any, ...], kwargs: dict[str, Any]) -> bytes | None:
    """The raw bytes of a LiveKit data message, whatever the callback's argument layout."""
    for arg in args:
        if isinstance(arg, (bytes, bytearray)):
            return bytes(arg)
    raw = kwargs.get("data")
    return bytes(raw) if isinstance(raw, (bytes, bytearray)) else None


class LiveKitCall:
    """One call in a LiveKit room: wires the pipeline and relays the learner's turns."""

    def __init__(
        self,
        session_id: str,
        options: LiveKitCallOptions,
        on_board_action: Callable[[dict], Any] | None,
        on_transcript: Callable[[str, str], Any] | None,
        on_learner_correction: Callable[[dict[str, Any]], Any] | None,
        on_status: Callable[[str], None] | None,
        brick_goals: BrickGoalRelay | None = None,
    ) -> None:
        self.session_id = session_id
        self.brick_goals = brick_goals
        self.options = options
        self.on_board_action = on_board_action
        self.on_transcript = on_transcript
        self.on_status = on_status
        self.transcription_quality = MiraTranscriptionQualityProcessor(session_id)
        self.transport = LiveKitTransport(
            url=settings.LIVEKIT_URL,
            token=options.agent_token,
            room_name=options.room_name,
            params=LiveKitParams(
                audio_in_enabled=True,
                audio_out_enabled=True,
                audio_in_sample_rate=16000,
                audio_out_sample_rate=24000,
            ),
        )
        self.transport.event_handler("on_connected")(self._connected)
        self.transport.event_handler("on_first_participant_joined")(self._learner_joined)
        self.transport.event_handler("on_disconnected")(self._disconnected)
        self.dispatcher = LiveKitEventDispatcher(
            transport=self.transport, session_id=session_id, on_transcript=on_transcript
        )
        self.learner_corrections = LearnerCorrectionRelay(
            session_id=session_id,
            send_event=self.dispatcher.broadcast_event,
            on_correction=on_learner_correction,
            enabled=options.exam_topic is None,
            api_key=options.openrouter_key,
            level=options.exam_level,
        )
        self.dispatcher.current_turn_id = options.initial_turn_id
        self.call_limits = LiveCallLimits(
            session_id=session_id,
            send_event=self.dispatcher.broadcast_event,
            end_call=lambda: self.task.cancel(),
            idle_timeout_secs=settings.MIRA_CALL_IDLE_TIMEOUT_SECS,
            max_duration_secs=settings.MIRA_CALL_MAX_DURATION_SECS,
        )
        self.dispatcher.on_response = self.call_limits.on_response
        # Incoming data packets from the learner: typed turns, cancellation, pings.
        self.transport.event_handler("on_data_received")(self._data_received)
        self.task = self._build_task()

    def _build_task(self) -> PipelineTask:
        options = self.options
        self.context = call_context(
            options.instructions, options.conversation_history, options.resume_session
        )
        user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
            self.context, user_params=learner_turn_params(options.pace)
        )
        user_aggregator.event_handler("on_user_turn_started")(self._learner_turn_started)
        user_aggregator.event_handler("on_user_turn_stopped")(self._learner_turn_stopped)
        voice = options.tts_voice or settings.MIRA_PIPECAT_TTS_VOICE
        pipeline = Pipeline(
            [
                self.transport.input(),
                _create_mira_deepgram_stt(
                    settings.DEEPGRAM_API_KEY, options.exam_topic, options.learner_name, self.session_id
                ),
                self.transcription_quality,
                user_aggregator,
                mira_llm(options.openrouter_key),
                MiraPedagogyProcessor(
                    user_id=options.user_id,
                    scenario_id=options.scenario_id,
                    on_board_action=self.on_board_action,
                    emit_reply_notes=False,
                ),
                # TTS stage matching the selected replay voice
                *create_mira_tts(
                    voice=voice,
                    rate=options.tts_rate,
                    volume=options.tts_volume,
                    pitch=options.tts_pitch,
                    session_id=self.session_id,
                ),
                self.dispatcher,
                self.transport.output(),
                assistant_aggregator,
            ]
        )
        # LiveCallLimits owns inactivity (see app.services.live.pipecat.limits).
        return PipelineTask(
            pipeline, params=PipelineParams(allow_interruptions=True), idle_timeout_secs=None
        )

    async def run(self) -> None:
        logger.info(
            f"[MiraLiveKit] Starting LiveKit session in room {self.options.room_name} (session_id={self.session_id})"
        )
        self.call_limits.start()
        try:
            # The server owns Ctrl+C / SIGINT; a call must not take it over (also on Windows).
            await PipelineRunner(handle_sigint=False).run(self.task)
        finally:
            self.call_limits.stop()
            self.learner_corrections.close()
            # Hung up while Mira was still speaking: her reply is on screen, so save it.
            await asyncio.shield(self.dispatcher.replies.flush())
        logger.info(f"[MiraLiveKit] Pipeline ended (session_id={self.session_id})")
        if self.on_status:
            self.on_status("ended")

    # ── Room ──────────────────────────────────────────────────────────────

    async def _connected(self, _transport: Any) -> None:
        logger.info(
            f"[MiraLiveKit] Transport connected to room {self.options.room_name} (session_id={self.session_id})"
        )
        if self.on_status:
            self.on_status("connected")

    async def _learner_joined(self, _transport: Any, participant: Any) -> None:
        participant_identity = getattr(participant, "identity", participant)
        logger.info(
            f"[MiraLiveKit] Learner joined room {self.options.room_name} "
            f"(session_id={self.session_id}, participant={participant_identity})"
        )

    async def _disconnected(self, _transport: Any) -> None:
        logger.info(
            f"[MiraLiveKit] Transport disconnected from room {self.options.room_name} "
            f"(session_id={self.session_id})"
        )
        if self.on_status:
            self.on_status("ended")

    async def _data_received(self, *args: Any, **kwargs: Any) -> None:
        try:
            data = _data_payload(args, kwargs)
            if not data:
                return
            message = json.loads(data.decode("utf-8"))
            message_type = message.get("type")
            if message_type == "ping":
                await self.dispatcher.broadcast_event(
                    {"type": "pong", "ping_id": message.get("ping_id")}
                )
            elif message_type == "cancel":
                self.dispatcher.current_turn_id += 1
                await self.dispatcher.broadcast_event(
                    {"type": "turn_cancelled", "turn_id": self.dispatcher.current_turn_id}
                )
                await self.task.queue_frame(InterruptionFrame())
            elif message_type in ("text", "user_transcript"):
                await self._typed_turn(str(message.get("text", "")).strip())
        except Exception as parse_err:
            logger.debug(f"[MiraLiveKit] Failed to process incoming data: {parse_err}")

    # ── Learner turns ─────────────────────────────────────────────────────

    async def _typed_turn(self, text: str) -> None:
        if not text:
            return
        self.call_limits.touch()
        self.dispatcher.current_turn_id += 1
        await self.dispatcher.broadcast_event(
            {"type": "user_text_start", "turn_id": self.dispatcher.current_turn_id, "text": text}
        )
        if self.on_transcript:
            await self.on_transcript("user", text)
        self.learner_corrections.check(
            text, self.dispatcher.current_turn_id, spoken=False, said_before=last_reply(self.context)
        )
        await self.task.queue_frame(
            LLMMessagesAppendFrame(messages=[{"role": "user", "content": text}], run_llm=True)
        )

    async def _learner_turn_started(self, _aggregator: Any, _strategy: Any) -> None:
        self.dispatcher.current_turn_id += 1
        await self.dispatcher.broadcast_event(
            {"type": "user_speech_start", "turn_id": self.dispatcher.current_turn_id}
        )

    async def _learner_turn_stopped(self, _aggregator: Any, _strategy: Any, message: Any) -> None:
        content = message.content or ""
        quality = self.transcription_quality.finish_turn()
        turn = learner_turn_text(content)
        self.call_limits.touch()
        if turn.text and self.on_transcript:
            await self.on_transcript("user", turn.text)
        # Possibly misheard words must never be marked as the learner's mistakes.
        if turn.text and not turn.partly_unsure:
            self.learner_corrections.check(
                turn.text, self.dispatcher.current_turn_id, said_before=last_reply(self.context)
            )
            if self.brick_goals:
                self.brick_goals.heard(turn.text, self.dispatcher.current_turn_id, self.dispatcher.broadcast_event)
        await self.dispatcher.broadcast_event(
            {
                "type": "user_speech_stop",
                "turn_id": self.dispatcher.current_turn_id,
                "text": turn.text,
                "transcription_uncertain": turn.unclear,
                "transcription_confidence": quality["mean_confidence"],
                "response_expected": bool(content.strip()),
            }
        )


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
    learner_name: str = DEFAULT_LEARNER_NAME,
    openrouter_key: str = "",
    exam_level: str = "B1",
    brick_goals: BrickGoalRelay | None = None,
) -> None:
    """Run an end-to-end LiveKit voice agent session inside a LiveKit room."""
    if LiveKitTransport is None:
        raise RuntimeError("LiveKit SDK is not installed.")
    options = LiveKitCallOptions(
        room_name=room_name,
        agent_token=agent_token,
        instructions=instructions,
        scenario_id=scenario_id,
        user_id=user_id,
        pace=pace,
        conversation_history=conversation_history,
        resume_session=resume_session,
        initial_turn_id=initial_turn_id,
        tts_voice=tts_voice,
        tts_rate=tts_rate,
        tts_volume=tts_volume,
        tts_pitch=tts_pitch,
        exam_topic=exam_topic,
        learner_name=learner_name,
        openrouter_key=openrouter_key,
        exam_level=exam_level,
    )
    call = LiveKitCall(
        session_id or uuid4().hex[:12],
        options,
        on_board_action=on_board_action,
        on_transcript=on_transcript,
        on_learner_correction=on_learner_correction,
        on_status=on_status,
        brick_goals=brick_goals,
    )
    await call.run()
