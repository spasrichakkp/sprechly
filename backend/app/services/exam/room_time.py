"""The time keeping of the exam room (a part of ``room_gate.ExamRoomGate``).

Time up never breaks an exchange. Mira only answers what has arrived, so while the learner
is speaking the examiner interrupts first and the course goes on when the sentence has been
transcribed. A question that was asked still gets its answer, a long talk leaves room for the
follow-up questions, and Mira's own turn in a segment (``Step.always``) is never skipped.
"""

import asyncio
from collections.abc import Awaitable, Callable

from app.content.telc_b2_oral import (
    ANSWER_SECS,
    CUT_WAIT_SECS,
    EXAMINER_LINES,
    QUESTIONS_SECS,
    SEGMENT_SECS,
    SPEECH_GRACE_SECS,
)


class RoomTime:
    """Clocks, segment times and the examiner's interruptions of the gate that mixes this in."""

    def _init_time(self, now: Callable[[], float]) -> None:
        self._now = now
        self._segment = ""
        self._segment_ends = 0.0
        self._expired = ""  # segment whose time is up while an exchange is still open
        self._owes_answer = False  # Mira spoke last: the learner has not replied yet
        self._cut_to: int | None = None  # where the course goes once an interrupted sentence arrives
        self._clocks: dict[str, asyncio.Task[None]] = {}

    def _start_segment(self) -> None:
        segment = self.run.step.segment
        if segment == self._segment:
            return
        self._segment = segment
        self._stalls = 0
        self._expired = ""
        self._run_segment_clock(segment, SEGMENT_SECS[segment])

    def _run_segment_clock(self, segment: str, secs: float) -> None:
        self._segment_ends = self._now() + secs
        self._clock("segment", secs, lambda: self._segment_time_up(segment))

    def _extend_segment(self, seconds: float) -> None:
        """The examiner's own words do not use up the candidates' time."""
        if seconds and "segment" in self._clocks:
            self._run_segment_clock(self._segment, max(0.0, self._segment_ends + seconds - self._now()))

    def _start_talk_clock(self) -> None:
        step, index = self.run.step, self.run.index
        if not step.max_secs or {"talk", "talk-grace"} & self._clocks.keys():
            return
        self._clock("talk", step.max_secs, lambda: self._talk_time_up(index))
        needed = step.max_secs + SPEECH_GRACE_SECS + QUESTIONS_SECS
        self._extend_segment(max(0.0, needed - (self._segment_ends - self._now())))

    def _after_time_up(self, segment: str) -> int:
        """Where the course goes when time is up: Mira's still missing turn, else the next segment."""
        steps = self.run.steps
        last = max(i for i, step in enumerate(steps) if step.segment == segment)
        return next((i for i in range(self.run.index + 1, last + 1) if steps[i].always), last + 1)

    def _leaves(self, segment: str, index: int) -> bool:
        return index >= len(self.run.steps) or self.run.steps[index].segment != segment

    async def _segment_time_up(self, segment: str) -> None:
        if self.run.finished or self.run.step.segment != segment or self._cut_to is not None:
            return
        self._expired = segment
        if self._speaking or self._mira_busy:
            self._wait_out(segment, SPEECH_GRACE_SECS)
        elif self._owes_answer:
            self._wait_out(segment, ANSWER_SECS)
        else:
            await self._move_on(segment)

    def _wait_out(self, segment: str, secs: float) -> None:
        self._clock("grace", secs, lambda: self._grace_over(segment))

    async def _grace_over(self, segment: str) -> None:
        if self._expired != segment or self._mira_busy or self._cut_to is not None:
            return
        if not self._speaking:
            await self._move_on(segment)
            return
        target = self._after_time_up(segment)
        if self._leaves(segment, target):  # else Mira still has a turn: the sentence may end
            await self._cut_off(target)

    async def _talk_time_up(self, index: int) -> None:
        if self.run.index != index or self.run.finished or self._cut_to is not None:
            return
        if self._speaking:
            self.run.done_requested = True  # the talk ends with this sentence
            self._clock("talk-grace", SPEECH_GRACE_SECS, lambda: self._cut_talk(index))
            return
        await self._cut_talk(index)

    async def _cut_talk(self, index: int) -> None:
        if self.run.index != index or self.run.finished or self._cut_to is not None:
            return
        self.stop_timer()
        if self._speaking:
            await self._cut_off(index + 1)
            return
        following = self.run.steps[index + 1]
        async with self._floor:
            await self._examiner(EXAMINER_LINES["time_up"], more=bool(following.cue or following.examiner))
        await self._enter(self.run.jump(index + 1))

    async def _cut_off(self, target: int) -> None:
        """The examiner interrupts; the browser closes the microphone so that the sentence ends."""
        self._cut_to = target
        self._expired = ""
        self._clock("cut", CUT_WAIT_SECS, self._cut_unheard)
        async with self._floor:  # said before anything that follows the sentence
            await self._examiner(EXAMINER_LINES["time_up"], more=True, cut=True)

    def _take_cut(self) -> int | None:
        target, self._cut_to = self._cut_to, None
        if target is not None:
            self._cancel_clock("cut")
        return target

    async def _cut_unheard(self) -> None:
        """Nothing of the interrupted sentence arrived: go on without it."""
        target = self._take_cut()
        if target is not None and not self.run.finished:
            self._speaking = False
            await self._enter(self.run.jump(target))

    async def _move_on(self, segment: str) -> None:
        """The examiner ends this segment, or hands Mira the turn it still owes."""
        if self.run.finished or self.run.step.segment != segment:
            return
        # Mira owes no leftover reply of the old step to the new one.
        await self._enter(self.run.jump(self._after_time_up(segment)))

    def _clock(self, name: str, delay: float, callback: Callable[[], Awaitable[None]]) -> None:
        self._cancel_clock(name)

        async def wait() -> None:
            await asyncio.sleep(delay)
            if self._clocks.get(name) is asyncio.current_task():
                del self._clocks[name]
            await callback()

        self._clocks[name] = asyncio.create_task(wait())

    def _cancel_clock(self, name: str) -> None:
        task = self._clocks.pop(name, None)
        if task and task is not asyncio.current_task():
            task.cancel()
