"""The telc speaking course: Mira follows the steps of each Teil by the learner's turns."""

import asyncio

import pytest

from app.models.mira import ExamLevel
from app.services.exam.script import ScriptRun, build_script, closing_cue
from app.services.exam.script_turns import TurnKind, says_done, turn_kind
from app.services.live.prompts import b1_exam_session_config, exam_starter

SAMPLES = (("B1", 1, None), ("B1", 2, None), ("B1", 3, None), ("B2", 2, None), ("B2", 3, None))


def test_every_scripted_teil_has_steps_and_b2_teil1_has_none():
    for level, teil, topic in SAMPLES:
        steps = build_script(level, teil, topic, "Aylin")
        assert steps and all(step.label and step.cue for step in steps)
    assert build_script("B2", 1, None, "Aylin") is None


def test_teil1_asks_every_point_in_order_and_lets_the_learner_ask_back():
    steps = build_script("B1", 1, None, "Aylin")
    labels = [step.label for step in steps]
    assert labels[:3] == ["Name & Alter", "Herkunft", "Wohnen"]
    assert labels.count("Du fragst Mira") == 2 and labels[-1] == "Du fragst Mira (Schluss)"
    assert "Wie heißt du?" in steps[0].cue


def test_teil3_uses_the_cue_points_of_the_task():
    from app.content.exam_b1 import B1_EXAM_TOPICS

    task = B1_EXAM_TOPICS["3"]["tasks"][0]
    steps = build_script("B1", 3, task["title"], "Aylin")
    points = [p for p in task["subpoints"] if p != "…"]
    assert [s.label for s in steps[: len(points)]] == points
    assert [s.label for s in steps[-2:]] == ["Eigener Punkt", "Einigung"]
    assert all(step.turns == 2 for step in steps[: len(points)])


def test_a_short_talk_ends_at_the_first_pause_after_enough_words():
    run = ScriptRun(build_script("B1", 2, None, "Aylin"), "Aylin")
    first = run.learner_turn("Sie sagt, dass sie gern im Zentrum wohnt.")
    assert first.held and first.cue is None and run.index == 0
    second = run.learner_turn(" ".join(["wort"] * 30))
    assert not second.held and run.index == 1 and second.cue == run.steps[1].cue


def test_pauses_alone_never_end_a_talk():
    run = ScriptRun(build_script("B1", 2, None, "Aylin"), "Aylin")
    for _ in range(8):
        assert run.learner_turn("Ja.").held
    assert run.index == 0
    nudge = run.finish_talk()  # silence after only a few words: Mira encourages, the step stays
    assert run.index == 0 and "go on" in nudge.cue


@pytest.mark.parametrize("text", [
    "Hallo.",
    "Hallo Mira. Guten Tag. Was haben wir heute diskutiert?Hallo.Kannst Du mich hören?",
    "Ich frage, was haben wir diskutiert?",
    "Nein, ich gar nicht verstehen, gut verstehen. Was haben wir heute diskutiert?",
    "Entschuldigung, was soll ich jetzt machen?",
    "Kannst du die Frage bitte wiederholen?",
])
def test_a_greeting_or_a_question_for_help_never_moves_the_course(text):
    run = ScriptRun(build_script("B2", 2, None, "Aylin"), "Aylin", index=1)
    decision = run.learner_turn(text)
    assert turn_kind(text) is TurnKind.HELP
    assert run.index == 1 and not decision.held and "answer exactly that" in decision.cue
    assert run.steps[1].hint in decision.cue


@pytest.mark.parametrize("text", [
    "Hallo, ich heiße Aylin und komme aus Izmir.",
    "Am Anfang konnte ich die Leute dort nicht verstehen, weil sie sehr schnell gesprochen haben und ich erst seit "
    "wenigen Wochen in diesem Land war, deshalb habe ich jeden Abend Vokabeln gelernt und viel nachgefragt.",
    "Das war es wert, weil ich viel gelernt habe.",
])
def test_answers_are_not_mistaken_for_help_or_the_end(text):
    assert turn_kind(text) is TurnKind.CONTENT and not says_done(text)


def test_an_unheard_turn_does_not_count():
    run = ScriptRun(build_script("B2", 2, None, "Aylin"), "Aylin", index=1)
    decision = run.learner_turn("<MIRA_AUDIO_UNCLEAR>")
    assert run.index == 1 and decision.cue is None and not decision.held


def test_every_step_tells_the_learner_what_to_do():
    for level, teil, topic in SAMPLES:
        assert all(step.hint for step in build_script(level, teil, topic, "Aylin"))


def test_the_script_ends_with_a_closing_cue_and_stays_finished():
    steps = build_script("B2", 2, None, "Aylin")
    run = ScriptRun(steps, "Aylin")
    decisions = [run.learner_turn(" ".join(["wort"] * 30)) for _ in range(len(steps))]
    assert decisions[-1].finished and decisions[-1].cue == closing_cue("Aylin")
    assert run.learner_turn("noch ein Satz").cue is None


def test_a_reconnect_resumes_at_the_saved_step():
    run = ScriptRun(build_script("B1", 1, None, "Aylin"), "Aylin", index=4)
    assert run.index == 4 and run.learner_turn("Antwort").index == 5


def test_partner_rounds_get_the_script_rule_and_the_first_step_as_opening():
    config = b1_exam_session_config("B1", "en", "partner", 3, None)
    assert "[Next step." in config["instructions"]
    assert "Planning task" in exam_starter("partner", 3, "B1", None, "Aylin")
    # B2 Teil 1 keeps the examiner stages, the coach keeps its own course
    assert "[Next step." not in b1_exam_session_config("B2", "en", "partner", 1, None, exam_level=ExamLevel.B2)["instructions"]
    assert "[Next step." not in b1_exam_session_config("B1", "en", "teacher", 3, None)["instructions"]


@pytest.mark.asyncio
async def test_gate_holds_a_presentation_then_adds_the_next_cue_and_counts_each_turn_once():
    from pipecat.frames.frames import EndFrame, LLMContextFrame
    from pipecat.pipeline.pipeline import Pipeline
    from pipecat.pipeline.runner import PipelineRunner
    from pipecat.pipeline.task import PipelineTask
    from pipecat.processors.aggregators.llm_context import LLMContext
    from pipecat.processors.frame_processor import FrameProcessor

    from app.services.exam.script_gate import ScriptGate

    context = LLMContext(messages=[{"role": "system", "content": "Teil 2"}])
    events: list[dict] = []
    reached: list[LLMContextFrame] = []

    async def send(event: dict) -> None:
        events.append(event)

    class FakeLLM(FrameProcessor):
        async def process_frame(self, frame, direction):
            await super().process_frame(frame, direction)
            if isinstance(frame, LLMContextFrame):
                reached.append(frame)
            await self.push_frame(frame, direction)

    steps = build_script("B1", 2, None, "Aylin")
    gate = ScriptGate(ScriptRun(steps, "Aylin"), context, send)
    task = PipelineTask(Pipeline([gate, FakeLLM()]), enable_rtvi=False)
    runner = asyncio.create_task(PipelineRunner(handle_sigint=False).run(task))
    await asyncio.sleep(0.1)

    # short first pause: held, and the handler and the frame see the same single turn
    context.add_message({"role": "user", "content": "Sie mag es ruhig."})
    assert gate.reply_held("Sie mag es ruhig.") is True
    await task.queue_frames([LLMContextFrame(context=context)])
    await asyncio.sleep(0.05)
    assert reached == [] and gate.run.turns == 1
    assert events[-1]["talk"] == {"words": 4, "target": 30} and events[-1]["hint"] == steps[0].hint

    long_turn = " ".join(["wort"] * 30)
    context.add_message({"role": "user", "content": long_turn})
    await task.queue_frames([LLMContextFrame(context=context)])  # the frame comes first this time
    await asyncio.sleep(0.05)
    assert gate.reply_held(long_turn) is False and gate.run.index == 1
    assert len(reached) == 1 and context.messages[-1]["content"] == steps[1].cue
    assert events[-1]["type"] == "exam_script" and events[-1]["index"] == 1

    await task.queue_frames([EndFrame()])
    await asyncio.wait_for(runner, 5)


@pytest.mark.asyncio
async def test_gate_ends_a_talk_on_the_button_or_after_silence(monkeypatch):
    from pipecat.processors.aggregators.llm_context import LLMContext

    from app.services.exam import script_run
    from app.services.exam.script_gate import ScriptGate

    monkeypatch.setattr(script_run, "EARLY_SILENCE_SECS", 0.02)
    steps = build_script("B1", 2, None, "Aylin")
    events: list[dict] = []
    pushed: list[str] = []

    async def send(event: dict) -> None:
        events.append(event)

    def new_gate() -> ScriptGate:
        context = LLMContext(messages=[])
        gate = ScriptGate(ScriptRun(steps, "Aylin"), context, send)

        async def push(frame, direction=None):
            pushed.append(context.messages[-1]["content"])

        gate.push_frame = push
        return gate

    text = " ".join(["wort"] * 15)  # above the floor, below the target
    gate = new_gate()
    assert gate.reply_held(text) is True
    await asyncio.sleep(0.08)
    assert gate.run.index == 1 and pushed == [steps[1].cue]

    gate = new_gate()
    gate.learner_turn_started()
    await gate.finish_talk()  # pressed mid-sentence: decided when the sentence ends
    assert gate.run.index == 0
    assert gate.reply_held(text) is False and gate.run.index == 1
    gate.stop_timer()
