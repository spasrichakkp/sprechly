"""The exam room of the full B2 oral exam: the examiner, the clock and the handovers.

A ``ScriptGate`` whose steps also have an examiner (``full_exam.py``). The examiner's lines
are fixed text, spoken in a second voice and sent to the browser as ``examiner`` events, so
they never depend on the language model. A new part opens with a signal and its
announcement (``exam_section``, see ``announce.py``). The gate brings a stalled conversation
going again; the times of the segments and talks are kept by ``room_time.py``.
"""

import asyncio
import base64
import time
from collections.abc import Awaitable, Callable
from typing import Any

from loguru import logger
from pipecat.frames.frames import Frame
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.frame_processor import FrameDirection

from app.content.telc_b2_oral import (
    ANSWER_SECS,
    EXAMINER_LINES,
    EXAMINER_VOICE,
    HELP_LINE,
    SECTION_TITLES,
    STALL_LINES,
)
from app.services.exam.announce import (
    END_PART,
    PCM_BYTES_PER_SEC,
    Synthesize,
    announcement_pcm,
    examiner_voice,
    section_event,
)
from app.services.exam.full_exam import build_full_exam
from app.services.exam.room_time import RoomTime
from app.services.exam.script_gate import ScriptGate, SendEvent
from app.services.exam.script_run import OPEN_TURNS, Decision, ScriptRun
from app.services.live.pipecat.tts import synthesize_aura2_pcm

MIRA_START_TIMEOUT_SECS = 25  # a reply that never starts must not block the clock


class ExamRoomGate(RoomTime, ScriptGate):
    def __init__(
        self,
        run: ScriptRun,
        context: LLMContext,
        send_event: SendEvent,
        voice: str = EXAMINER_VOICE,
        synthesize: Synthesize = synthesize_aura2_pcm,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        super().__init__(run, context, send_event)
        self._voice = voice
        self._synthesize = synthesize
        self._init_time(now)
        self._floor = asyncio.Lock()  # held while the examiner hands over
        self._mira_busy = False
        self._after = ""  # examiner line due when Mira has finished
        self._stalls = 0
        self._part: int | None = run.step.part  # the part the browser shows
        self._last_line = ""

    # ── Called by the call ────────────────────────────────────────────────

    async def open(self) -> None:
        """The examiner opens the exam."""
        self._part = None  # so that the first part is announced
        await self._enter(Decision(False, self.run.step.cue or None, self.run.index, False, advanced=True))

    async def resume(self) -> None:
        self._part = self.run.step.part
        self._start_segment()
        await self._announce()

    def learner_turn_started(self) -> None:
        super().learner_turn_started()
        self._owes_answer = False
        if self._expired:  # an answer that begins after time up gets the same time again
            self._wait_out(self._expired, ANSWER_SECS)
        self._start_talk_clock()

    def reply_held(self, text: str) -> bool:
        """Mira stays silent when she listens to a talk or when the examiner speaks next."""
        held = super().reply_held(text)
        if self._cut_to is not None:
            return True  # the examiner interrupted and goes on
        decision = self._decisions.get(self._handler_turns)
        if held or decision is None:
            return held
        if decision.advanced:
            return decision.finished or not decision.cue
        return bool(decision.help or decision.cue)  # the examiner answers or encourages

    def mira_response(self, phase: str) -> None:
        if phase == "start":
            self._mira_busy = True
            self._cancel_clock("mira")
            return
        self._mira_busy = False
        self._owes_answer = phase == "done"
        self._cancel_clock("mira")
        self._clock("mira-done", 0, self._after_mira)

    async def stall(self) -> None:
        """Nobody has spoken for a while: the examiner helps the conversation along."""
        busy = self._speaking or self._mira_busy or self._floor.locked() or self._cut_to is not None
        if busy or self.run.finished or (self.run.talking and self.run.words):
            return
        if self._stalls < len(STALL_LINES):
            line = STALL_LINES[self._stalls].format(name=self.run.learner)
            self._stalls += 1
            await self._examiner(line)
        elif self.run.step.turns >= OPEN_TURNS:
            await self._move_on(self._segment)

    def close(self) -> None:
        super().close()
        for name in list(self._clocks):
            self._cancel_clock(name)

    async def cleanup(self) -> None:
        self.close()
        await super().cleanup()

    # ── Steps ─────────────────────────────────────────────────────────────

    async def _deliver(self, decision: Decision, frame: Frame) -> None:
        try:
            await asyncio.wait_for(self._reported.wait(), 2)  # keep the transcript in order
        except TimeoutError:
            pass
        cut_to = self._take_cut()
        expired, self._expired = self._expired, ""
        if cut_to is not None:  # the examiner has already said that time is up
            decision = self.run.jump(cut_to)
        elif expired and not decision.finished and self.run.step.segment == expired and not self.run.step.always:
            decision = self.run.jump(self._after_time_up(expired))
            if decision.finished or self.run.step.segment != expired:
                await self._examiner(EXAMINER_LINES["time_up"], more=True)
        if self.run.step.segment == expired and not decision.finished:
            self._expired = expired  # Mira still has a turn in it
        if decision.help:
            await self._announce()
            await self._examiner(HELP_LINE.format(task=self.run.step.hint))
        elif decision.advanced:
            await self._enter(decision)
        elif decision.cue:  # said "finished" after very little
            await self._announce()
            await self._encourage()
        else:
            await self._announce()
            if not decision.held:
                await self.push_frame(frame, FrameDirection.DOWNSTREAM)

    async def _speak(self, decision: Decision) -> None:
        """A talk ended without a new turn (button, silence)."""
        if decision.advanced:
            await self._enter(decision)
        elif decision.cue:
            await self._encourage()

    async def _encourage(self) -> None:
        await self._examiner(STALL_LINES[0].format(name=self.run.learner))

    async def _enter(self, decision: Decision) -> None:
        """Begin a step: the examiner first, then Mira if the step gives them something to do."""
        async with self._floor:
            await self._hand_over(decision)

    async def _hand_over(self, decision: Decision) -> None:
        self._owes_answer = False
        self.stop_timer()
        self._cancel_clock("talk")
        if decision.finished:
            self.close()
            await self._close_part()
            await self._signal(END_PART)
            await self._examiner(EXAMINER_LINES["closing"])
            await self._announce(finished=True)
            return
        step = self.run.step
        self._start_segment()
        if step.examiner and step.part != self._part:
            await self._begin_part(step.examiner, more=bool(step.cue))
        else:
            await self._announce()
            if step.examiner:
                await self._examiner(step.examiner, more=bool(step.cue))
                await self._announce()  # the segment's time without the examiner's words
        self._after = step.after
        if step.cue:
            self._context.add_message({"role": "user", "content": step.cue})
            self._mira_busy = True
            self._clock("mira", MIRA_START_TIMEOUT_SECS, self._mira_missing)
            await self._start_reply()

    async def _begin_part(self, intro: str, more: bool = False) -> None:
        """Close the last part, signal and announce the new one, then introduce it."""
        part = self.run.step.part
        signal = asyncio.create_task(self._announcement(part))
        speech = asyncio.create_task(self._synthesize(intro, self._voice))
        await self._close_part()
        self._part = part
        await self._announce()
        await self._signal(part, signal)
        await self._examiner(intro, more=more, speech=speech)
        await self._announce()

    async def _close_part(self) -> None:
        """Thank the candidates for the part that ends, unless the examiner just did."""
        if self._part is not None and self._last_line != EXAMINER_LINES["time_up"]:
            await self._examiner(EXAMINER_LINES["section_end"], more=True)

    def _announcement(self, part: int) -> Awaitable[bytes]:
        return announcement_pcm(part, SECTION_TITLES[part], self._voice, self._synthesize)

    async def _signal(self, part: int, audio: Awaitable[bytes] | None = None) -> None:
        """The beeps and the announcement of a part."""
        pcm = await (audio or self._announcement(part))
        self._extend_segment(len(pcm) / PCM_BYTES_PER_SEC)
        await self._send(section_event(part, SECTION_TITLES[part], pcm))

    async def _examiner(
        self, text: str, more: bool = False, speech: Awaitable[bytes] | None = None, cut: bool = False
    ) -> None:
        """Say a fixed line as the examiner; ``more``: the examiner or Mira goes on right after;
        ``cut``: it interrupts the learner."""
        try:
            audio = await (speech or self._synthesize(text, self._voice))
        except Exception as err:  # noqa: BLE001 - without audio the line is still shown
            logger.warning(f"[ExamRoomGate] examiner speech failed: {type(err).__name__}")
            audio = b""
        self._last_line = text
        self._extend_segment(len(audio) / PCM_BYTES_PER_SEC)
        self._context.add_message({"role": "user", "content": f"[The examiner said to both candidates: {text}]"})
        await self._send({
            "type": "examiner", "text": text, "more": more, "cut": cut,
            "data": base64.b64encode(audio).decode("ascii"),
        })

    async def _send(self, event: dict[str, Any]) -> None:
        try:
            await self._send_event(event)
        except Exception as err:  # noqa: BLE001 - the browser may have gone
            logger.debug(f"[ExamRoomGate] {event['type']} not sent: {err}")

    async def _after_mira(self) -> None:
        after, self._after = self._after, ""
        if after:
            async with self._floor:
                if self.run.step.part != self._part:
                    await self._begin_part(after)
                else:
                    await self._examiner(after)
        if self._expired and not self._speaking:
            self._wait_out(self._expired, ANSWER_SECS)  # a question that was asked gets its answer

    async def _mira_missing(self) -> None:
        self._mira_busy = False
        await self._after_mira()

    def _event_extras(self) -> dict[str, Any]:
        return {
            "part": self._part,
            "segment_seconds_left": max(0, round(self._segment_ends - self._now())),
        }


def full_exam_gate(
    topics: tuple[str, ...],
    learner: str,
    index: int,
    mira_voice: str | None,
    context: LLMContext,
    send_event: SendEvent,
) -> ExamRoomGate:
    run = ScriptRun(build_full_exam(topics, learner), learner, index)
    return ExamRoomGate(run, context, send_event, voice=examiner_voice(mira_voice))
