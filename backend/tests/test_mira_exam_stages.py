"""B2 Teil 1 (Eurasia format): two minutes uninterrupted, then examiner questions, then 1C."""

import asyncio

import pytest
from pipecat.frames.frames import EndFrame, LLMContextFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.frame_processor import FrameProcessor

from app.services.exam import stages as mira_exam_stages
from app.services.exam.stages import CLOSE_CUE, B2Teil1StageGate, B2Teil1Stages, partner_presentation

TOPIC = "Beschreiben Sie, wie Sie sich ein gutes Studium vorstellen."


class Clock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def test_talk_is_never_answered_and_the_examiner_stops_it_after_two_minutes():
    clock = Clock()
    stages = B2Teil1Stages(TOPIC, "Aylin", now=clock)
    assert stages.on_learner_context() == (True, None)  # the examiner's greeting runs

    assert stages.learner_turn_started() is True  # first words start 1A
    for _ in range(5):  # pauses inside the talk end turns, but Mira stays silent
        stages.learner_turn_stopped()
        assert stages.holds_reply()
        assert stages.on_learner_context() == (False, None)
        clock.t += 20
        stages.learner_turn_started()
    clock.t += 20  # 120 s since the start, learner still mid-sentence
    assert stages.on_talk_time_up() is None and stages.stage == "talk_over"
    stages.learner_turn_stopped()
    reply, cue = stages.on_learner_context()  # the sentence ended: now the examiner stops them
    assert reply and "two minutes of the talk are over" in cue and "FIRST examiner question" in cue
    assert stages.stage == "questions"


def test_a_learner_who_keeps_talking_is_cut_off_after_the_grace_time():
    clock = Clock()
    stages = B2Teil1Stages(TOPIC, "Aylin", now=clock)
    stages.learner_turn_started()
    clock.t += 120
    assert stages.on_talk_time_up() is None
    cue = stages.on_stop_grace_over()
    assert "Vielen Dank, die Zeit ist leider um." in cue and stages.stage == "questions"


def test_a_learner_who_finishes_early_is_thanked_after_a_long_silence():
    clock = Clock()
    stages = B2Teil1Stages(TOPIC, "Aylin", now=clock)
    stages.learner_turn_started()
    clock.t += 70
    stages.learner_turn_stopped()
    clock.t += mira_exam_stages.EARLY_FINISH_SILENCE_SECS - 1
    assert stages.on_silence() is None  # a thinking pause is not the end
    clock.t += 2
    cue = stages.on_silence()
    assert "has finished the talk" in cue and stages.stage == "questions"


def test_two_examiner_questions_then_mira_presents_then_teil_1_closes():
    clock = Clock()
    stages = B2Teil1Stages(TOPIC, "Aylin", stage="questions", now=clock)
    assert stages.on_learner_context() == (True, None)  # answer 1 → question 2
    reply, cue = stages.on_learner_context()  # answer 2 → 1C
    assert stages.stage == "partner"
    title, aspects, aspect = partner_presentation(TOPIC)
    assert title != TOPIC and f'"{title}"' in cue and 'explain' in cue and f'"{aspect}"' in cue
    assert "five or six sentences" in cue and "Aylin" in cue
    assert stages.on_learner_context() == (True, CLOSE_CUE)  # the explanation → close
    assert stages.stage == "done"


def test_questions_move_on_after_ninety_seconds_even_after_one_answer():
    clock = Clock()
    stages = B2Teil1Stages(TOPIC, "Aylin", stage="questions", now=clock)
    clock.t += mira_exam_stages.QUESTIONS_SECS + 1
    _reply, cue = stages.on_learner_context()
    assert stages.stage == "partner" and "Stage 1C" in cue


def test_a_reconnect_keeps_the_remaining_talk_time():
    clock = Clock()
    stages = B2Teil1Stages(TOPIC, "Aylin", stage="talk", stage_elapsed=100, now=clock)
    assert stages.holds_reply() and round(stages.talk_seconds_left()) == 20


@pytest.mark.asyncio
async def test_gate_holds_the_talk_and_the_examiner_speaks_when_time_is_up(monkeypatch):
    monkeypatch.setattr(mira_exam_stages, "TALK_SECS", 0.2)
    monkeypatch.setattr(mira_exam_stages, "EARLY_FINISH_SILENCE_SECS", 5)
    context = LLMContext(messages=[{"role": "system", "content": "Teil 1"}])
    events: list[dict] = []
    reached_llm: list[LLMContextFrame] = []

    async def send(event: dict) -> None:
        events.append(event)

    class FakeLLM(FrameProcessor):
        async def process_frame(self, frame, direction):
            await super().process_frame(frame, direction)
            if isinstance(frame, LLMContextFrame):
                reached_llm.append(frame)
            await self.push_frame(frame, direction)

    gate = B2Teil1StageGate(B2Teil1Stages(TOPIC, "Aylin"), context, send)
    task = PipelineTask(Pipeline([gate, FakeLLM()]), enable_rtvi=False)
    runner = asyncio.create_task(PipelineRunner(handle_sigint=False).run(task))
    await asyncio.sleep(0.1)

    await gate.learner_turn_started()
    context.add_message({"role": "user", "content": "Ein gutes Studium braucht gute Lehrmethoden."})
    await gate.learner_turn_stopped()
    await task.queue_frames([LLMContextFrame(context=context)])
    await asyncio.sleep(0.05)
    assert reached_llm == []  # held: Mira does not answer during the talk

    await asyncio.sleep(0.3)  # two (test) minutes are over and the learner is silent
    assert len(reached_llm) == 1
    assert "two minutes of the talk are over" in context.messages[-1]["content"]
    assert [event["stage"] for event in events] == ["talk", "questions"]
    assert events[0]["label"].startswith("1A") and "seconds_left" in events[0]

    await task.queue_frames([EndFrame()])
    await asyncio.wait_for(runner, 5)
