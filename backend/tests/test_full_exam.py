"""The full telc B2 oral exam: course, examiner, times and rating."""

import asyncio

import pytest
from pipecat.processors.aggregators.llm_context import LLMContext

from app.content.telc_b2_oral import (
    EXAMINER_LINES,
    QUESTIONS_SECS,
    SECTION_TITLES,
    SEGMENT_SECS,
    SPEECH_GRACE_SECS,
    TALK_MAX_SECS,
)
from app.services.exam.announce import PCM_BYTES_PER_SEC, announcement_pcm
from app.services.exam.full_exam import build_full_exam
from app.services.exam.room_gate import ExamRoomGate
from app.services.exam.script_run import ScriptRun

TOPICS = (
    "Berichten Sie von einer Reise oder einem längeren Aufenthalt in einer anderen Stadt oder einem anderen "
    "Land. Was haben Sie dort erlebt, was hat Sie überrascht und welche Erfahrungen nehmen Sie daraus mit?",
    "Vier-Tage-Woche bei vollem Lohnausgleich",
    "Internationaler Kulturabend",
)
LONG = " ".join(["wort"] * 60)


class Room:
    """A gate with fake speech, model and browser; ``log`` is what happens, in order."""

    def __init__(self) -> None:
        self.log: list[tuple[str, str]] = []
        self.events: list[dict] = []
        self.context = LLMContext(messages=[])

        async def send(event: dict) -> None:
            self.events.append(event)
            if event["type"] == "examiner":
                self.log.append(("examiner", event["text"]))
            elif event["type"] == "exam_section":
                self.log.append(("signal", event["title"]))

        async def speak(text: str, voice: str) -> bytes:
            return b"\x00\x00"

        self.gate = ExamRoomGate(
            ScriptRun(build_full_exam(TOPICS, "Aylin"), "Aylin"), self.context, send, synthesize=speak
        )

        async def push(frame, direction=None):
            self.log.append(("mira", self.context.messages[-1]["content"]))

        self.gate.push_frame = push

    async def say(self, text: str) -> bool:
        """A learner turn as the call reports it; returns whether Mira stays silent."""
        self.gate.learner_turn_started()
        held = self.gate.reply_held(text)
        self.gate.turn_reported()
        self.context.add_message({"role": "user", "content": text})
        await self.gate._deliver(self.gate._decisions[self.gate._handler_turns], object())
        return held

    async def mira_done(self) -> None:
        self.gate.mira_response("done")
        await asyncio.sleep(0.01)

    @property
    def step(self) -> str:
        return self.gate.run.step.label

    @property
    def part(self) -> int:
        return next(e for e in reversed(self.events) if e["type"] == "exam_script")["part"]


def line(key: str, **fields: str) -> tuple[str, str]:
    return ("examiner", EXAMINER_LINES[key].format(**fields))


def signal(part: int) -> tuple[str, str]:
    return ("signal", SECTION_TITLES[part])


@pytest.mark.asyncio
async def test_the_examiner_runs_the_exam_in_telc_order():
    room = Room()
    await room.gate.open()
    assert room.log == [signal(0), line("welcome", name="Aylin")]
    assert await room.say("Ich bin Aylin und lerne Deutsch für meinen Beruf.") is False  # Mira introduces herself
    await room.mira_done()
    assert await room.say("Ja, ich koche auch gern.") is True  # warm-up over: the examiner begins Teil 1
    assert room.log[-3:] == [line("section_end"), signal(1), line("part1", name="Aylin")]
    assert room.step == "Ihr Vortrag" and room.part == 1
    assert await room.say(" ".join(["wort"] * 140)) is True  # still talking
    assert await room.say("Ich bin fertig.") is False
    assert room.log[-2] == line("part1_ask_mira") and room.log[-1][0] == "mira"
    await room.mira_done()
    assert await room.say("Wir sind mit dem Zug gefahren.") is False  # second question
    await room.mira_done()
    await room.say("Ja, auf jeden Fall.")  # Mira's talk
    assert room.log[-2] == line("part1_mira_talk") and "give your talk" in room.log[-1][1]
    await room.mira_done()
    assert room.log[-1] == line("part1_ask_learner", name="Aylin")
    await room.say("Wie lange warst du dort?")
    await room.mira_done()
    await room.say("Würdest du das wieder machen?")  # Mira answers, then the examiner opens Teil 2
    assert room.part == 1  # her answer still belongs to Teil 1
    await room.mira_done()
    assert room.log[-3:] == [line("section_end"), signal(2), line("part2", name="Aylin", topic=f"„{TOPICS[1]}“")]
    assert room.part == 2
    assert await room.say(LONG) is False
    assert room.log[-2] == line("part2_mira")
    room.gate.close()


@pytest.mark.asyncio
async def test_help_is_answered_by_the_examiner_and_keeps_the_step():
    room = Room()
    await room.gate.open()
    assert await room.say("Entschuldigung, was soll ich jetzt machen?") is True
    assert room.log[-1][0] == "examiner" and "Stellen Sie sich Mira kurz vor" in room.log[-1][1]
    assert room.step == "Sich vorstellen"
    room.gate.close()


@pytest.mark.asyncio
async def test_time_moves_the_exam_on_and_ends_it_with_the_closing_words(monkeypatch):
    from app.services.exam import room_gate, room_time

    async def short_signal(*args, **kwargs) -> bytes:
        return b""  # the signal's length is added to the running part

    monkeypatch.setattr(room_time, "SEGMENT_SECS", {key: 0.03 for key in SEGMENT_SECS})
    monkeypatch.setattr(room_time, "ANSWER_SECS", 0.03)
    monkeypatch.setattr(room_gate, "ANSWER_SECS", 0.03)
    monkeypatch.setattr(room_gate, "announcement_pcm", short_signal)
    room = Room()

    async def push(frame, direction=None):
        room.gate.mira_response("done")

    room.gate.push_frame = push
    await room.gate.open()
    await asyncio.sleep(0.5)  # nobody speaks: every segment runs out
    assert room.gate.run.finished
    assert room.log[-3:] == [line("section_end"), signal(4), line("closing")]
    assert [title for who, title in room.log if who == "signal"] == [SECTION_TITLES[part] for part in range(5)]
    spoken = [text for who, text in room.log if who == "examiner"]
    assert spoken.index(EXAMINER_LINES["part1"].format(name="Aylin")) < spoken.index(
        EXAMINER_LINES["part3"].format(name="Aylin", topic=f"„{TOPICS[2]}“")
    )
    assert room.events[-1] == {"type": "exam_stage", "stage": "done", "label": "Aufgabe beendet"}


@pytest.mark.asyncio
async def test_a_talk_is_stopped_after_its_time(monkeypatch):
    room = Room()
    await room.gate.open()
    await room.say("Hallo, ich bin Aylin.")
    await room.say("Schön.")
    assert room.step == "Ihr Vortrag"
    await room.gate._talk_time_up(room.gate.run.index)
    assert line("time_up") in room.log and room.log[-2] == line("part1_ask_mira")
    room.gate.close()


@pytest.mark.asyncio
async def test_a_stalled_conversation_gets_two_nudges_then_an_open_part_ends():
    room = Room()
    await room.gate.open()
    room.gate.run.jump(next(i for i, s in enumerate(room.gate.run.steps) if s.label == "Lösungen und Fazit"))
    room.gate._start_segment()
    for _ in range(2):
        await room.gate.stall()
        assert room.step == "Lösungen und Fazit"
    await room.gate.stall()
    assert room.step == "Ihr erster Vorschlag"
    room.gate.close()


def _part(teil: int, text: str) -> dict:
    return {"teil": teil, "topic_title": "T", "turns": [{"role": "user", "content": text}]}


@pytest.mark.asyncio
async def test_rating_uses_the_telc_grid_without_pronunciation(client, learner_openrouter_key, monkeypatch):
    from app.services.exam import oral_grading

    async def reply(*args, **kwargs):
        rating = '{"grade": "B", "comment": "Gut."}'
        return f'{{"expression": {rating}, "task": {rating}, "accuracy": {rating}}}'

    monkeypatch.setattr(oral_grading, "complete_json", reply)
    response = await client.post("/api/mira/exam/oral-result", json={"parts": [_part(1, "a"), _part(2, "b")]})
    assert response.status_code == 200, response.text
    result = response.json()
    assert [part["points"] for part in result["parts"]] == [15, 15, 0]
    assert result["points"] == 30 and result["points_possible"] == 38 and result["verdict"] == "failed"
    full = await client.post(
        "/api/mira/exam/oral-result", json={"parts": [_part(1, "a"), _part(2, "b"), _part(3, "c")]}
    )
    assert full.json()["points"] == 45 and full.json()["verdict"] == "passed"
    empty = await client.post("/api/mira/exam/oral-result", json={"parts": [_part(1, "  ")]})
    assert empty.status_code == 422


@pytest.mark.asyncio
async def test_the_examiners_words_do_not_use_up_the_candidates_time():
    room = Room()

    async def speak(text: str, voice: str) -> bytes:
        return b"\x00" * 48_000 * 20  # twenty seconds of speech

    room.gate._synthesize = speak
    announced = await announcement_pcm(0, SECTION_TITLES[0], "voice", speak)
    await room.gate.open()
    spoken = 20 + len(announced) / PCM_BYTES_PER_SEC
    assert room.events[-1]["segment_seconds_left"] == pytest.approx(SEGMENT_SECS["warmup"] + spoken, abs=1)
    room.gate.close()


async def _to_the_first_talk(room: Room) -> int:
    await room.gate.open()
    await room.say("Hallo, ich bin Aylin.")
    await room.say("Schön.")
    assert room.step == "Ihr Vortrag"
    return room.gate.run.index


@pytest.mark.asyncio
async def test_mira_asks_about_an_interrupted_talk_only_after_hearing_it():
    room = Room()
    talk = await _to_the_first_talk(room)
    room.gate.learner_turn_started()
    before = len(room.log)
    await room.gate._talk_time_up(talk)
    await room.gate._cut_talk(talk)  # the sentence is still running when the grace is over
    assert room.log[before:] == [line("time_up")]
    assert room.events[-1]["cut"] is True and room.step == "Ihr Vortrag"
    await room.gate.stall()  # no nudge in the middle of the interruption
    assert room.log[before:] == [line("time_up")]

    text = " ".join(["wort"] * 150)
    assert room.gate.reply_held(text) is True
    room.gate.turn_reported()
    room.context.add_message({"role": "user", "content": text})
    await room.gate._deliver(room.gate._decisions[room.gate._handler_turns], object())
    assert [who for who, _ in room.log[before:]] == ["examiner", "examiner", "mira"]
    assert room.log[-2] == line("part1_ask_mira")
    heard = [message["content"] for message in room.context.messages]
    assert heard.index(text) < heard.index(room.log[-1][1])
    assert room.step == "Miras Anschlussfrage 1"
    room.gate.close()


@pytest.mark.asyncio
async def test_an_interrupted_sentence_that_never_arrives_does_not_block_the_exam(monkeypatch):
    from app.services.exam import room_time

    monkeypatch.setattr(room_time, "CUT_WAIT_SECS", 0.01)
    room = Room()
    talk = await _to_the_first_talk(room)
    room.gate.learner_turn_started()
    await room.gate._cut_talk(talk)
    await asyncio.sleep(0.05)
    assert room.step == "Miras Anschlussfrage 1"
    room.gate.close()


@pytest.mark.asyncio
async def test_a_question_asked_before_time_is_up_still_gets_its_answer():
    room = Room()
    await _to_the_first_talk(room)
    await room.say(" ".join(["wort"] * 140))
    await room.say("Ich bin fertig.")
    assert room.step == "Miras Anschlussfrage 1"
    await room.mira_done()
    await room.gate._segment_time_up("t1a")
    assert room.step == "Miras Anschlussfrage 1"  # the examiner waits
    before = len(room.log)
    await room.say("Das war im letzten Jahr.")
    assert room.log[before] == line("time_up") and room.log[before + 1] == line("part1_mira_talk")
    assert room.step == "Miras Vortrag"
    room.gate.close()


@pytest.mark.asyncio
async def test_time_up_never_skips_miras_introduction():
    room = Room()
    await room.gate.open()
    room.gate.learner_turn_started()
    await room.gate._segment_time_up("warmup")
    await room.gate._grace_over("warmup")  # still speaking: nobody interrupts, Mira's turn is open
    assert room.log[-1] == line("welcome", name="Aylin")
    assert await room.say("Und erzähl mir ein bisschen über dich.") is False
    assert room.step == "Mira stellt sich vor" and "Introduce yourself" in room.log[-1][1]
    await room.mira_done()
    assert room.step == "Mira stellt sich vor"
    await room.say("Ich auch.")
    assert room.log[-3:] == [line("section_end"), signal(1), line("part1", name="Aylin")]
    room.gate.close()


@pytest.mark.asyncio
async def test_a_late_talk_keeps_time_for_the_follow_up_questions():
    room = Room()
    await _to_the_first_talk(room)
    room.gate._run_segment_clock("t1a", 10)  # little of the part is left when the talk begins
    room.gate.learner_turn_started()
    left = room.gate._segment_ends - room.gate._now()
    assert left == pytest.approx(TALK_MAX_SECS + SPEECH_GRACE_SECS + QUESTIONS_SECS, abs=1)
    room.gate.close()


@pytest.mark.asyncio
async def test_no_nudge_while_the_examiner_hands_over():
    room = Room()
    await room.gate.open()
    async with room.gate._floor:
        before = len(room.log)
        await room.gate.stall()
        assert len(room.log) == before
    room.gate.close()
