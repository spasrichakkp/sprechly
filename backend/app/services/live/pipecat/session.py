"""One Pipecat call: build the pipeline (STT → LLM → TTS) and run it on the WebSocket."""

import asyncio
import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from fastapi import WebSocket, WebSocketDisconnect
from loguru import logger
from pipecat.frames.frames import LLMMessagesAppendFrame, LLMRunFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams
from starlette.websockets import WebSocketState

from app.content.exam_b2_telc import TELC
from app.core.config import settings
from app.services.bausteine.voice import BrickGoalRelay
from app.services.exam.announce import round_section_event
from app.services.exam.room_gate import ExamRoomGate, full_exam_gate
from app.services.exam.script import ScriptRun, build_script
from app.services.exam.script_gate import ScriptGate
from app.services.exam.stages import B2Teil1StageGate, B2Teil1Stages
from app.services.exam.topics import b2_format
from app.services.learner.identity import DEFAULT_LEARNER_NAME
from app.services.live.pipecat import diagnostics
from app.services.live.pipecat.board import MiraPedagogyProcessor
from app.services.live.pipecat.components import (
    call_context,
    learner_turn_params,
    mira_llm,
    report_provider_errors,
)
from app.services.live.pipecat.corrections import LearnerCorrectionRelay, last_reply
from app.services.live.pipecat.limits import LiveCallLimits
from app.services.live.pipecat.round_end import MiraTurnStopStrategy, RoundEnd
from app.services.live.pipecat.serializer import MiraWebsocketFrameSerializer
from app.services.live.pipecat.stt import (
    MiraTranscriptionQualityProcessor,
    _create_mira_deepgram_stt,
    learner_turn_text,
)
from app.services.live.pipecat.transport import MiraWebsocketTransport
from app.services.live.pipecat.tts import AURA2_GERMAN_VOICES, create_mira_tts
from app.services.live.prompts import exam_starter
from app.services.llm.openrouter import model_chain


@dataclass(frozen=True, slots=True)
class PipecatCallOptions:
    """What the browser asked for when it opened the call."""

    instructions: str
    scenario_id: str
    user_id: str
    sample_rate: int
    pace: str
    exam_mode: str | None
    exam_teil: int | None
    exam_topic: str | None
    exam_level: str
    learner_name: str
    exam_stage: str | None
    exam_stage_elapsed: float
    exam_step: int
    who_starts: str
    resume_session: bool
    conversation_history: list[dict[str, str]] | None
    initial_turn_id: int
    tts_voice: str | None
    tts_rate: str
    tts_volume: str
    tts_pitch: str
    openrouter_key: str = field(default="", repr=False)
    exam_full_topics: tuple[str, ...] = ()  # full B2 exam: the tasks of Teil 1-3

    @property
    def mira_opens_exam(self) -> bool:
        return (
            self.who_starts == "mira"
            and self.exam_mode in {"partner", "teacher"}
            and bool(self.exam_teil)
        )

    @property
    def is_b2_teil1_partner(self) -> bool:
        return (
            self.exam_mode == "partner"
            and self.exam_level == "B2"
            and self.exam_teil == 1
            and b2_format(1, self.exam_topic) != TELC  # the telc format is a script, not examiner stages
        )


class PipecatCall:
    """One live call: wires the pipeline stages and reacts to the learner's turns."""

    def __init__(
        self,
        websocket: WebSocket,
        session_id: str,
        options: PipecatCallOptions,
        on_board_action: Callable[[dict[str, Any]], Any] | None,
        on_transcript: Callable[[str, str], Any] | None,
        on_learner_correction: Callable[[dict[str, Any]], Any] | None,
        brick_goals: BrickGoalRelay | None = None,
    ) -> None:
        self.websocket = websocket
        self.brick_goals = brick_goals
        self.session_id = session_id
        self.options = options
        self.on_board_action = on_board_action
        self.on_transcript = on_transcript
        self.started_at = time.monotonic()
        self.send = self._send_event
        self.serializer = MiraWebsocketFrameSerializer(
            sample_rate=options.sample_rate,
            send_event=self.send,
            on_transcript=on_transcript,
            initial_turn_id=options.initial_turn_id,
            session_id=session_id,
        )
        self.transcription_quality = MiraTranscriptionQualityProcessor(session_id)
        # Exam simulation holds all feedback until its evaluation.
        self.learner_corrections = LearnerCorrectionRelay(
            session_id=session_id,
            send_event=self.send,
            on_correction=on_learner_correction,
            enabled=options.exam_mode is None,
            api_key=options.openrouter_key,
            level=options.exam_level,
        )
        self.call_limits = LiveCallLimits(
            session_id=session_id,
            send_event=self.send,
            end_call=lambda: self.task.cancel(),
            idle_timeout_secs=settings.MIRA_CALL_IDLE_TIMEOUT_SECS,
            max_duration_secs=settings.MIRA_CALL_MAX_DURATION_SECS,
        )
        self.serializer.on_learner_text = self._typed_learner_text
        self.round_end = RoundEnd(session_id, self.send, None, self.current_turn_id)
        self.serializer.on_finish = self._finish_round
        self.serializer.on_response = self._mira_response
        self.serializer.on_stall = self._stalled
        self.serializer.on_step_done = self._talk_done
        self.context = call_context(
            options.instructions, options.conversation_history, options.resume_session
        )
        self.stage_gate = self._b2_teil1_gate()
        self.script_gate = self._script_gate()
        self.model = model_chain(settings.MIRA_PIPECAT_MODEL)[0]
        # Match the replay button's exact voice and delivery settings.
        self.voice = options.tts_voice or settings.MIRA_PIPECAT_TTS_VOICE
        self.tts_provider = "deepgram_tts" if self.voice in AURA2_GERMAN_VOICES else "edge_tts"
        self.task: PipelineTask

    def _b2_teil1_gate(self) -> B2Teil1StageGate | None:
        """B2 Teil 1 in the Eurasia format: the server holds Mira back during the two-minute
        talk and moves through 1A → 1B → 1C (see app.services.exam.stages)."""
        options = self.options
        if not options.is_b2_teil1_partner:
            return None
        stages = B2Teil1Stages(
            options.exam_topic,
            options.learner_name,
            stage=options.exam_stage or "intro",
            stage_elapsed=options.exam_stage_elapsed,
        )
        return B2Teil1StageGate(stages, self.context, self.send)

    def _script_gate(self) -> ScriptGate | None:
        """The telc course of a partner round (B1 Teil 1-3, B2 Teil 2-3): the server moves Mira
        from step to step by the learner's turns (see app.services.exam.script)."""
        options = self.options
        if options.exam_mode != "partner" or not options.exam_teil:
            return None
        if options.exam_full_topics and options.exam_level == "B2":
            return full_exam_gate(
                options.exam_full_topics, options.learner_name, options.exam_step, options.tts_voice,
                self.context, self.send,
            )
        steps = build_script(options.exam_level, options.exam_teil, options.exam_topic, options.learner_name)
        if steps is None:
            return None
        run = ScriptRun(steps, options.learner_name, options.exam_step)
        return ScriptGate(run, self.context, self.send)

    def current_turn_id(self) -> int:
        return self.serializer.current_turn_id

    async def _send_event(self, event: dict[str, Any]) -> None:
        """Send one event to the browser; after it hung up, late events are dropped.

        The learner's last turn often finishes after the browser closed the socket
        ("Prüfung beenden" mid-sentence); its transcript is already saved by then.
        """
        websocket = self.websocket
        if (
            websocket.client_state != WebSocketState.CONNECTED
            or websocket.application_state != WebSocketState.CONNECTED
        ):
            return
        try:
            await websocket.send_json(event)
        except (WebSocketDisconnect, RuntimeError) as exc:
            diagnostics.log_event(
                "event_dropped_after_disconnect",
                session_id=self.session_id,
                event_type=str(event.get("type")),
                error_type=type(exc).__name__,
            )

    # ── Pipeline ──────────────────────────────────────────────────────────

    def build_task(self) -> PipelineTask:
        options = self.options
        transport = MiraWebsocketTransport(
            websocket=self.websocket,
            params=FastAPIWebsocketParams(
                audio_in_enabled=True,
                audio_out_enabled=True,
                audio_in_sample_rate=16000,
                audio_out_sample_rate=24000,
                add_wav_header=False,
                serializer=self.serializer,
            ),
        )
        user_params = learner_turn_params(options.pace)
        stop_strategy = next(
            (
                strategy
                for strategy in user_params.user_turn_strategies.stop
                if isinstance(strategy, MiraTurnStopStrategy)
            ),
            None,
        )
        self.round_end.stop_strategy = stop_strategy
        user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
            self.context, user_params=user_params
        )
        user_aggregator.event_handler("on_user_turn_started")(self._learner_turn_started)
        user_aggregator.event_handler("on_user_turn_stopped")(self._learner_turn_stopped)

        # Fail explicitly rather than starting a connected but deaf session.
        if not settings.DEEPGRAM_API_KEY or not options.openrouter_key:
            raise ValueError("Pipecat requires DEEPGRAM_API_KEY and the learner's OpenRouter key")
        stt = _create_mira_deepgram_stt(
            settings.DEEPGRAM_API_KEY, options.exam_topic, options.learner_name, self.session_id
        )
        # Mira's own presentation in B2 Teil 1 needs room for five or six sentences.
        llm = mira_llm(options.openrouter_key, max_tokens=450 if self.stage_gate or self.script_gate else 250)
        tts_stage = create_mira_tts(
            voice=self.voice,
            rate=options.tts_rate,
            volume=options.tts_volume,
            pitch=options.tts_pitch,
            session_id=self.session_id,
        )
        tts = tts_stage[0]
        pedagogy = MiraPedagogyProcessor(
            user_id=options.user_id,
            scenario_id=options.scenario_id,
            on_board_action=self.on_board_action,
            emit_reply_notes=False,
        )
        pipeline = Pipeline(
            [
                transport.input(),
                *([stt, self.transcription_quality] if stt else []),
                user_aggregator,
                *([self.stage_gate] if self.stage_gate else []),
                *([self.script_gate] if self.script_gate else []),
                self.round_end,
                llm,
                pedagogy,
                *tts_stage,
                transport.output(),
                assistant_aggregator,
            ]
        )
        task = PipelineTask(
            pipeline,
            params=PipelineParams(audio_in_sample_rate=16000, audio_out_sample_rate=24000),
            # LiveCallLimits owns inactivity: Pipecat's own timeout would close the
            # socket silently and the browser would reconnect.
            idle_timeout_secs=None,
        )
        for provider, service in (
            ("deepgram_stt", stt),
            ("openrouter_llm", llm),
            (self.tts_provider, tts),
        ):
            report_provider_errors(
                service,
                provider,
                session_id=self.session_id,
                send_event=self.send,
                turn_id=self.current_turn_id,
            )
        tts.event_handler("on_tts_request")(self._tts_request)
        transport.event_handler("on_client_disconnected")(self._client_disconnected)
        task.event_handler("on_pipeline_started")(self._pipeline_started)
        return task

    async def run(self) -> None:
        diagnostics.log_event(
            "session_started",
            session_id=self.session_id,
            scenario_id=self.options.scenario_id,
            exam_mode=self.options.exam_mode,
            exam_teil=self.options.exam_teil,
            sample_rate=self.options.sample_rate,
            pace=self.options.pace,
            resumed=self.options.resume_session,
        )
        self.task = self.build_task()
        try:
            await PipelineRunner(handle_sigint=False).run(self.task)
        except asyncio.CancelledError:
            diagnostics.log_event(
                "session_cancelled", session_id=self.session_id, duration_ms=self._elapsed_ms()
            )
        except Exception as exc:
            await self._report_failure(exc)
        finally:
            self.call_limits.stop()
            self.round_end.stop()
            if self.script_gate:
                self.script_gate.close()
            self.learner_corrections.close()
            # Hung up while Mira was still speaking: her reply is on screen, so save it.
            await asyncio.shield(self.serializer.replies.flush())

    def _elapsed_ms(self) -> int:
        return round((time.monotonic() - self.started_at) * 1000)

    async def _report_failure(self, exc: Exception) -> None:
        diagnostics.log_event(
            "session_error",
            session_id=self.session_id,
            error_type=type(exc).__name__,
            error=str(exc)[:600],
            turn_id=self.current_turn_id(),
            duration_ms=self._elapsed_ms(),
            level="error",
        )
        logger.exception(
            json.dumps(
                {
                    "event": "session_exception",
                    "session_id": self.session_id,
                    "error_type": type(exc).__name__,
                },
                separators=(",", ":"),
            )
        )
        await self.send({"type": "error", "message": f"Pipecat voice error: {exc}"})

    # ── Learner turns ─────────────────────────────────────────────────────

    def _mira_response(self, phase: str) -> None:
        self.call_limits.on_response(phase)
        if isinstance(self.script_gate, ExamRoomGate):
            self.script_gate.mira_response(phase)

    async def _stalled(self) -> None:
        if isinstance(self.script_gate, ExamRoomGate) and not self.round_end.closing:
            await self.script_gate.stall()

    def _finish_round(self) -> None:
        if self.script_gate:
            self.script_gate.close()
        self.round_end.request()

    async def _talk_done(self) -> None:
        if self.script_gate and not self.round_end.closing:
            self.call_limits.touch()
            await self.script_gate.finish_talk()

    def _typed_learner_text(self, text: str, turn_id: int) -> None:
        self.call_limits.touch()
        self.learner_corrections.check(text, turn_id, spoken=False, said_before=last_reply(self.context))

    async def _learner_turn_started(self, _aggregator: Any, _strategy: Any) -> None:
        diagnostics.log_event(
            "learner_turn_started", session_id=self.session_id, turn_id=self.current_turn_id() + 1
        )
        await self.serializer.begin_turn()
        self.round_end.learner_turn_started()
        if self.stage_gate:
            await self.stage_gate.learner_turn_started()
        if self.script_gate:
            self.script_gate.learner_turn_started()

    async def _learner_turn_stopped(self, _aggregator: Any, _strategy: Any, message: Any) -> None:
        try:
            await self._report_learner_turn(message.content or "")
        finally:
            # Only now may a round that is ending report back: this turn is saved and sent.
            self.round_end.learner_turn_stopped()

    async def _report_learner_turn(self, content: str) -> None:
        # During the B2 Teil 1 talk the turn is kept but Mira does not reply.
        reply_held = bool(self.stage_gate and self.stage_gate.stages.holds_reply())
        if self.script_gate:
            reply_held = self.script_gate.reply_held(content)
        if self.stage_gate:
            await self.stage_gate.learner_turn_stopped()
        quality = self.transcription_quality.finish_turn()
        turn = learner_turn_text(content)
        uncertain = turn.unclear
        turn_id = self.current_turn_id()
        diagnostics.log_event(
            "learner_turn_stopped",
            session_id=self.session_id,
            turn_id=turn_id,
            transcript_characters=len(turn.text),
            transcription_segments=quality["segments"],
            unsure_segments=quality["unsure_segments"],
            dropped_segments=quality["dropped_segments"],
            mean_stt_confidence=quality["mean_confidence"],
            transcription_uncertain=uncertain,
            level="warning" if turn.partly_unsure else "info",
        )
        # Don't relay internal starter prompt frames as user spoken turns to client
        if not turn.partly_unsure and content.startswith("[") and content.endswith("]"):
            return
        self.call_limits.touch()
        if turn.text and self.on_transcript:
            await self.on_transcript("user", turn.text)
        # Possibly misheard words must never be marked as the learner's mistakes.
        if turn.text and not turn.partly_unsure:
            self.learner_corrections.check(turn.text, turn_id, said_before=last_reply(self.context))
            if self.brick_goals:
                self.brick_goals.heard(turn.text, turn_id, self.send)
        await self.send(
            {
                "type": "user_speech_stop",
                "turn_id": turn_id,
                "text": turn.text,
                "transcription_uncertain": uncertain,
                "transcription_confidence": quality["mean_confidence"],
                "response_expected": bool(content.strip())
                and not reply_held
                and not self.round_end.closing,
                "reply_held": reply_held,
            }
        )
        if self.script_gate:
            self.script_gate.turn_reported()

    # ── Call lifecycle ────────────────────────────────────────────────────

    async def _tts_request(self, _service: Any, context_id: str, text: str) -> None:
        # Record request size and identity only; never persist spoken content.
        diagnostics.log_event(
            "edge_tts_request",
            session_id=self.session_id,
            context_id=context_id,
            turn_id=self.serializer.response_turn_id or self.current_turn_id(),
            text_characters=len(text),
        )

    async def _client_disconnected(self, _transport: Any, _ws: Any) -> None:
        diagnostics.log_event(
            "client_disconnected",
            session_id=self.session_id,
            turn_id=self.current_turn_id(),
            level="warning",
        )
        await self.task.cancel()

    async def _pipeline_started(self, _task: Any, _frame: Any) -> None:
        diagnostics.log_event(
            "pipeline_ready",
            session_id=self.session_id,
            model=self.model,
            tts_voice=self.voice,
            tts_provider=self.tts_provider,
            turn_id=self.current_turn_id(),
        )
        await self.send(
            {
                "type": "ready",
                "sample_rate": 24000,
                "model": f"pipecat+{self.model}",
                "provider": "pipecat",
                "session_id": self.session_id,
                "tts_provider": self.tts_provider,
                "tts_voice": self.voice,
                "call_limits": {
                    "idle_timeout_secs": self.call_limits.idle_timeout_secs,
                    "max_duration_secs": self.call_limits.max_duration_secs,
                },
            }
        )
        self.call_limits.start()
        if self.stage_gate:
            await self.stage_gate.resume()
        if self.script_gate:
            await self.script_gate.resume()
        if self.options.resume_session and self.context.messages[-1].get("role") == "user":
            diagnostics.log_event(
                "pending_response_resumed",
                session_id=self.session_id,
                turn_id=self.current_turn_id(),
            )
            await self.task.queue_frames([LLMRunFrame()])
            return
        if self.options.mira_opens_exam:
            await self._open_exam()

    async def _open_exam(self) -> None:
        options = self.options
        if isinstance(self.script_gate, ExamRoomGate):
            await self.script_gate.open()  # the examiner opens, not Mira
            return
        if options.exam_mode == "partner" and options.exam_teil in (1, 2, 3):
            await self.send(await round_section_event(
                options.exam_level, options.exam_teil, options.exam_topic, self.voice
            ))
        starter = exam_starter(
            options.exam_mode or "",
            options.exam_teil or 0,
            options.exam_level,
            options.exam_topic,
            options.learner_name,
        )
        await asyncio.sleep(0.4)
        await self.task.queue_frames(
            [LLMMessagesAppendFrame(messages=[{"role": "user", "content": starter}], run_llm=True)]
        )


async def run_pipecat_session(
    websocket: WebSocket,
    instructions: str,
    scenario_id: str,
    user_id: str,
    sample_rate: int = 24000,
    pace: str = "balanced",
    on_board_action: Callable[[dict[str, Any]], Any] | None = None,
    on_transcript: Callable[[str, str], Any] | None = None,
    on_learner_correction: Callable[[dict[str, Any]], Any] | None = None,
    exam_mode: str | None = None,
    exam_teil: int | None = None,
    exam_topic: str | None = None,
    exam_level: str = "B1",
    learner_name: str = DEFAULT_LEARNER_NAME,
    exam_stage: str | None = None,
    exam_stage_elapsed: float = 0.0,
    exam_step: int = 0,
    exam_full_topics: tuple[str, ...] = (),
    who_starts: str = "mira",
    resume_session: bool = False,
    conversation_history: list[dict[str, str]] | None = None,
    initial_turn_id: int = 0,
    session_id: str | None = None,
    tts_voice: str | None = None,
    tts_rate: str = "+0%",
    tts_volume: str = "+25%",
    tts_pitch: str = "+0Hz",
    openrouter_key: str = "",
    brick_goals: BrickGoalRelay | None = None,
) -> None:
    """Run one real-time Pipecat call on the WebSocket until it ends."""
    diagnostics.ensure_voice_log()
    options = PipecatCallOptions(
        instructions=instructions,
        scenario_id=scenario_id,
        user_id=user_id,
        sample_rate=sample_rate,
        pace=pace,
        exam_mode=exam_mode,
        exam_teil=exam_teil,
        exam_topic=exam_topic,
        exam_level=exam_level,
        learner_name=learner_name,
        exam_stage=exam_stage,
        exam_stage_elapsed=exam_stage_elapsed,
        exam_step=exam_step,
        exam_full_topics=exam_full_topics,
        who_starts=who_starts,
        resume_session=resume_session,
        conversation_history=conversation_history,
        initial_turn_id=initial_turn_id,
        tts_voice=tts_voice,
        tts_rate=tts_rate,
        tts_volume=tts_volume,
        tts_pitch=tts_pitch,
        openrouter_key=openrouter_key,
    )
    call = PipecatCall(
        websocket,
        session_id or uuid4().hex[:12],
        options,
        on_board_action=on_board_action,
        on_transcript=on_transcript,
        on_learner_correction=on_learner_correction,
        brick_goals=brick_goals,
    )
    await call.run()
