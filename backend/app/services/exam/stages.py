"""B2 Teil 1 ("Über ein Thema sprechen") as the Eurasia Institut runs it, enforced by the server.

The prompt alone cannot keep Mira quiet: every pause of the learner ends a turn and
Pipecat asks the model for a reply. ``B2Teil1Stages`` decides, turn by turn, what the
examiner may do, and ``B2Teil1StageGate`` (between the learner's turns and the model)
applies it:

* ``intro``     the examiner's greeting; the learner's first words start 1A.
* ``talk``      1A: the learner speaks for two minutes. Their turns are recorded but no
                reply is generated, so nobody interrupts.
* ``talk_over`` the two minutes are up while the learner is mid-sentence: the examiner
                waits for the sentence to end (at most ``STOP_GRACE_SECS``), then stops them.
* ``questions`` 1B: the examiner asks one question per turn, two in total (or until
                ``QUESTIONS_SECS`` have passed).
* ``partner``   1C: Mira, as candidate B, gives a short presentation and the examiner
                asks the learner to explain one named aspect of it.
* ``done``      the examiner thanks the learner and closes Teil 1; the browser then ends
                the round and starts the evaluation.

Learners who finish their talk early fall silent; after ``EARLY_FINISH_SILENCE_SECS``
of silence the examiner thanks them and moves on to 1B, as an examiner would.
Each stage change is sent to the browser as ``{"type": "exam_stage", ...}``.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any

from loguru import logger
from pipecat.frames.frames import Frame, LLMContextFrame
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from app.content.exam_b2 import B2_EXAM_TOPICS

TALK_SECS = 120
STOP_GRACE_SECS = 15
EARLY_FINISH_SILENCE_SECS = 12
QUESTIONS_SECS = 90
QUESTIONS_MAX_ANSWERS = 2

STAGES = ("intro", "talk", "talk_over", "questions", "partner", "done")

# What the browser shows for each stage (Teil 1A/1B/1C of the PDF).
STAGE_LABELS = {
    "talk": "1A · Deine Präsentation (ca. 2 Minuten) – Mira hört nur zu",
    "talk_over": "1A · Die Zeit ist um – bitte komm zum Schluss",
    "questions": "1B · Fragen der Prüferin",
    "partner": "1C · Mira präsentiert – mach dir Notizen, danach erläuterst du einen Aspekt",
    "done": "Teil 1 beendet",
}


def partner_presentation(topic: str | None) -> tuple[str, list[str], str]:
    """Mira's own 1C topic: the next topic of the list, its cue points and the aspect to explain."""
    topics = B2_EXAM_TOPICS["1"]["topics"]
    index = next((i for i, item in enumerate(topics) if item["title"] == topic), -1)
    chosen = topics[(index + 1) % len(topics)]
    aspects = chosen["subpoints"][:3]
    return chosen["title"], aspects, aspects[1] if len(aspects) > 1 else aspects[0]


def stop_cue(early: bool) -> str:
    if early:
        return (
            "[Stage 1B begins: the candidate has finished the talk. As the examiner (Sie), thank them in one "
            "short sentence and ask the FIRST examiner question about something they said. Ask only one question.]"
        )
    return (
        "[Stage 1B begins: the two minutes of the talk are over. As the examiner (Sie), stop the candidate "
        "politely in one short sentence (for example 'Vielen Dank, die Zeit ist leider um.') and ask the FIRST "
        "examiner question about something they said. Ask only one question.]"
    )


def partner_cue(topic: str | None, learner_name: str) -> str:
    title, aspects, aspect = partner_presentation(topic)
    return (
        "[Stage 1C begins. As the examiner, thank the candidate in one short sentence and say that now the "
        "partner, Mira, presents. Then, as Mira (candidate B), give a short presentation of five or six "
        f"sentences on the topic \"{title}\", covering: {', '.join(aspects)}. Then, as the examiner (Sie), ask "
        f"{learner_name} to explain in about half a minute what Mira said about \"{aspect}\". Ask nothing else.]"
    )


CLOSE_CUE = (
    "[Teil 1 is over. As the examiner (Sie), thank the candidate in one short sentence and say that Teil 1 "
    "is finished. Do not ask anything else.]"
)


class B2Teil1Stages:
    """The stage rules, without timers or Pipecat; ``now`` is injectable for tests."""

    def __init__(
        self,
        topic: str | None,
        learner_name: str,
        stage: str = "intro",
        stage_elapsed: float = 0.0,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        self.topic = topic
        self.learner_name = learner_name
        self._now = now
        self.stage = stage if stage in STAGES else "intro"
        if self.stage == "talk_over":
            self.stage = "talk"  # a reconnect lost the open sentence; the talk timer decides again
        self.stage_started = now() - max(0.0, stage_elapsed)
        self.in_turn = False
        self.answers = 0
        self.last_turn_stopped: float | None = None

    def _enter(self, stage: str) -> None:
        self.stage = stage
        self.stage_started = self._now()
        if stage == "questions":
            self.answers = 0

    def elapsed(self) -> float:
        return self._now() - self.stage_started

    def talk_seconds_left(self) -> float:
        return max(0.0, TALK_SECS - self.elapsed()) if self.stage == "talk" else 0.0

    def holds_reply(self) -> bool:
        """Learner turns get no reply while they give their talk."""
        return self.stage == "talk"

    def learner_turn_started(self) -> bool:
        """True when this first sentence starts the two-minute talk."""
        self.in_turn = True
        if self.stage == "intro":
            self._enter("talk")
            return True
        return False

    def learner_turn_stopped(self) -> None:
        self.in_turn = False
        self.last_turn_stopped = self._now()

    def on_learner_context(self) -> tuple[bool, str | None]:
        """A learner turn reached the model: (let the model reply?, stage cue to add first)."""
        if self.stage == "intro" or self.stage == "done":
            return True, None
        if self.stage == "talk":
            return False, None
        if self.stage == "talk_over":
            self._enter("questions")
            return True, stop_cue(early=False)
        if self.stage == "questions":
            self.answers += 1
            if self.answers >= QUESTIONS_MAX_ANSWERS or self.elapsed() >= QUESTIONS_SECS:
                self._enter("partner")
                return True, partner_cue(self.topic, self.learner_name)
            return True, None
        # partner: this turn is the learner's explanation of Mira's aspect.
        self._enter("done")
        return True, CLOSE_CUE

    def on_talk_time_up(self) -> str | None:
        """Two minutes are over: stop now, or wait for the open sentence (returns the cue to send)."""
        if self.stage != "talk":
            return None
        if self.in_turn:
            self._enter("talk_over")
            return None
        self._enter("questions")
        return stop_cue(early=False)

    def on_stop_grace_over(self) -> str | None:
        """The learner is still talking long after the two minutes: the examiner cuts in."""
        if self.stage != "talk_over":
            return None
        self._enter("questions")
        return stop_cue(early=False)

    def on_silence(self) -> str | None:
        """The learner has been silent for a while during the talk: they have finished early."""
        if self.stage != "talk" or self.in_turn or self.last_turn_stopped is None:
            return None
        if self._now() - self.last_turn_stopped < EARLY_FINISH_SILENCE_SECS:
            return None
        self._enter("questions")
        return stop_cue(early=True)


SendEvent = Callable[[dict[str, Any]], Awaitable[None]]


class B2Teil1StageGate(FrameProcessor):
    """Sits between the user aggregator and the LLM and applies ``B2Teil1Stages``."""

    def __init__(self, stages: B2Teil1Stages, context: LLMContext, send_event: SendEvent) -> None:
        super().__init__()
        self.stages = stages
        self._context = context
        self._send_event = send_event
        # One timer per purpose: the two-minute clock runs across the learner's pauses.
        self._timers: dict[str, asyncio.Task] = {}
        self._announced: str | None = None

    # ---- events from the pipeline (user aggregator handlers) ----
    async def learner_turn_started(self) -> None:
        self._cancel("silence")
        if self.stages.learner_turn_started():
            self._schedule("talk", TALK_SECS, self._talk_time_up)
            await self._announce()

    async def learner_turn_stopped(self) -> None:
        self.stages.learner_turn_stopped()
        if self.stages.stage == "talk":
            self._schedule("silence", EARLY_FINISH_SILENCE_SECS, self._silence)
        elif self.stages.stage == "talk_over":
            self._cancel("grace")  # the sentence ended; the gate stops the learner now

    async def resume(self) -> None:
        """After a reconnect in the middle of the talk, keep its clock running."""
        if self.stages.stage == "talk":
            self._schedule("talk", self.stages.talk_seconds_left(), self._talk_time_up)
        if self.stages.stage != "intro":
            await self._announce(force=True)

    # ---- frames ----
    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, LLMContextFrame) and direction == FrameDirection.DOWNSTREAM:
            if getattr(frame, "speculation", False) and self.stages.stage != "intro":
                return  # never answer a provisional turn while the stages decide
            reply, cue = self.stages.on_learner_context()
            if not reply:
                return
            if cue:
                self._context.add_message({"role": "user", "content": cue})
                self._cancel_all()
                await self._announce()
            await self.push_frame(frame, direction)
            return
        await self.push_frame(frame, direction)

    async def cleanup(self) -> None:
        self._cancel_all()
        await super().cleanup()

    # ---- timers ----
    def _schedule(self, name: str, delay: float, callback: Callable[[], Awaitable[None]]) -> None:
        self._cancel(name)

        async def run() -> None:
            await asyncio.sleep(delay)
            self._timers.pop(name, None)
            await callback()

        self._timers[name] = asyncio.create_task(run())

    def _cancel(self, name: str) -> None:
        timer = self._timers.pop(name, None)
        if timer and timer is not asyncio.current_task():
            timer.cancel()

    def _cancel_all(self) -> None:
        for name in list(self._timers):
            self._cancel(name)

    async def _talk_time_up(self) -> None:
        cue = self.stages.on_talk_time_up()
        if cue:
            await self._run_cue(cue)
        elif self.stages.stage == "talk_over":
            self._cancel("silence")
            await self._announce()
            self._schedule("grace", STOP_GRACE_SECS, self._stop_grace_over)

    async def _stop_grace_over(self) -> None:
        cue = self.stages.on_stop_grace_over()
        if cue:
            await self._run_cue(cue)

    async def _silence(self) -> None:
        cue = self.stages.on_silence()
        if cue:
            await self._run_cue(cue)

    async def _run_cue(self, cue: str) -> None:
        """A stage change without a learner turn: the examiner speaks on their own."""
        self._cancel_all()
        self._context.add_message({"role": "user", "content": cue})
        await self._announce()
        try:
            await self.push_frame(LLMContextFrame(context=self._context), FrameDirection.DOWNSTREAM)
        except Exception as err:  # noqa: BLE001 - a lost cue must not end the round
            logger.warning(f"[B2Teil1StageGate] could not start the examiner's turn: {err}")

    async def _announce(self, force: bool = False) -> None:
        stage = self.stages.stage
        if stage == "intro" or (stage == self._announced and not force):
            return
        self._announced = stage
        event: dict[str, Any] = {"type": "exam_stage", "stage": stage, "label": STAGE_LABELS.get(stage, "")}
        if stage == "talk":
            event["seconds_left"] = round(self.stages.talk_seconds_left())
        if stage == "partner":
            title, _aspects, aspect = partner_presentation(self.stages.topic)
            event.update(partner_topic=title, aspect=aspect)
        try:
            await self._send_event(event)
        except Exception as err:  # noqa: BLE001 - the browser may have gone; the stages go on
            logger.debug(f"[B2Teil1StageGate] stage event not sent: {err}")
