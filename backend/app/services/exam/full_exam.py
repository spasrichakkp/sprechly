"""The whole telc B2 oral exam as one script: warm-up, Teil 1, 2 and 3, with the examiner.

Built from the three chosen tasks. ``room_gate.py`` runs it: it speaks each step's examiner
lines, lets Mira (candidate B) act on the cue, keeps the times and moves on.
"""

from app.content.telc_b2_oral import (
    EXAMINER_LINES,
    STATEMENT_MAX_SECS,
    TALK_MAX_SECS,
)
from app.models.mira import ExamLevel
from app.services.exam.script_run import OPEN_TURNS, Step
from app.services.exam.topics import b2_partner_prompt, find_item

TALK_TARGET_WORDS = 130
STATEMENT_TARGET_WORDS = 35


def _cue(text: str) -> str:
    return (
        f"[Next step. {text} Never repeat a question you already asked. Do not do anything else and do not move "
        "on by yourself.]"
    )


def _warmup(name: str) -> tuple[Step, ...]:
    base = {"segment": "warmup", "part": 0}
    return (
        Step("Sich vorstellen", "", "Stellen Sie sich Mira kurz vor.",
             examiner=EXAMINER_LINES["welcome"].format(name=name), **base),
        Step("Mira stellt sich vor", _cue(
            "Introduce yourself to your partner in two or three sentences (invented, consistent: where you are "
            "from, what you do, a hobby), react to what they said and ask them one question."
        ), "Reagieren Sie auf Mira und beantworten Sie ihre Frage.", always=True, **base),
    )


def _part1(topic: str, name: str) -> tuple[Step, ...]:
    own = b2_partner_prompt(topic)
    first = {"segment": "t1a", "part": 1}
    second = {"segment": "t1b", "part": 1}
    return (
        Step("Ihr Vortrag", "", "Berichten Sie ca. 1½ Minuten über Ihre Erfahrung. Am Ende: „Ich bin fertig“.",
             examiner=EXAMINER_LINES["part1"].format(name=name), min_words=TALK_TARGET_WORDS,
             max_secs=TALK_MAX_SECS, **first),
        Step("Miras Anschlussfrage 1", _cue(
            "Ask ONE follow-up question about something your partner actually said in their talk. Your own talk "
            "comes later: do not ask about its topic."
        ), "Beantworten Sie Miras Frage.", examiner=EXAMINER_LINES["part1_ask_mira"], **first),
        Step("Miras Anschlussfrage 2", _cue(
            "React to the answer in one sentence and ask ONE more follow-up question on a different point."
        ), "Beantworten Sie Miras Frage.", **first),
        Step("Miras Vortrag", _cue(
            f"Name your topic and give your talk (about 8 to 10 clear sentences, one concrete experience, why it "
            f"mattered, how you see it today) on: '{own}'. End by saying that you are finished."
        ), "Hören Sie zu und stellen Sie Mira dann eine Frage zu ihrem Beitrag.",
             examiner=EXAMINER_LINES["part1_mira_talk"], after=EXAMINER_LINES["part1_ask_learner"].format(name=name),
             **second),
        Step("Ihre zweite Frage", _cue(
            "Answer your partner's question about your talk in two or three sentences."
        ), "Stellen Sie Mira noch eine weiterführende Frage.", **second),
    )


def _part2(topic: str, name: str) -> tuple[Step, ...]:
    item = find_item(ExamLevel.B2, 2, topic) or {}
    aspects = list(item.get("subpoints", ())) or ["Vorteile", "Nachteile"]
    second, third = aspects[1 % len(aspects)], aspects[2 % len(aspects)]
    base = {"segment": "t2", "part": 2}
    return (
        Step("Äußern Sie sich zum Text", _cue(
            "If your partner just asked you something about your talk, answer in one or two sentences; otherwise "
            "say only 'Gern.'"
        ), "Sagen Sie in höchstens einer Minute, worum es im Text geht und was Sie interessant finden.",
             after=EXAMINER_LINES["part2"].format(name=name, topic=f"„{topic}“"),
             min_words=STATEMENT_TARGET_WORDS, max_secs=STATEMENT_MAX_SECS, **base),
        Step("Miras Äußerung zum Text", _cue(
            "Comment on the text yourself in three sentences (one argument or aspect your partner did not "
            "mention, and your own opinion), then ask what they think."
        ), "Diskutieren Sie: Reagieren Sie auf Mira und begründen Sie Ihre Meinung.",
             examiner=EXAMINER_LINES["part2_mira"], **base),
        Step("Gegenposition", _cue(
            "Take the opposite side of your partner's position politely, with one argument and an example, and "
            "ask a counter-question."
        ), "Reagieren Sie auf das Gegenargument.", **base),
        Step(second, _cue(
            f"React directly to what they said and bring in the aspect '{second}' with your own experience."
        ), "Bringen Sie eigene Erfahrungen ein.", **base),
        Step(third, _cue(
            f"React, add the aspect '{third}' and ask what could be a solution."
        ), "Machen Sie einen Lösungsvorschlag.", **base),
        Step("Lösungen und Fazit", _cue(
            "React to their proposal, say where you agree and disagree and suggest a compromise. Keep discussing "
            "naturally from now on."
        ), "Diskutieren Sie weiter bis zum Ende der Zeit: Lösungen, Kompromiss, Fazit.", turns=OPEN_TURNS, **base),
    )


def _part3(topic: str, name: str) -> tuple[Step, ...]:
    item = find_item(ExamLevel.B2, 3, topic) or {}
    points = [p for p in item.get("subpoints", ()) if p.strip("… ")] or ["Wann und wo?", "Wer macht was?"]
    base = {"segment": "t3", "part": 3}
    steps = [Step(
        "Ihr erster Vorschlag", "", f"Beginnen Sie die Planung mit einem Vorschlag (z. B. {points[0]}).",
        examiner=EXAMINER_LINES["part3"].format(name=name, topic=f"„{topic}“"), **base,
    )]
    for point in points[1:]:
        steps.append(Step(point, _cue(
            "React to your partner's idea (agree with a reason, or object politely and offer an alternative). "
            f"Then turn to the point '{point}' with one suggestion or question."
        ), f"Planen Sie gemeinsam: {point}", **base))
    steps.append(Step("Einigung", _cue(
        "React, then sum up what you have agreed on so far and ask what is still missing or who does what. Keep "
        "planning naturally from now on."
    ), "Einigen Sie sich und verteilen Sie die Aufgaben.", turns=OPEN_TURNS, **base))
    return tuple(steps)


def build_full_exam(topics: tuple[str, ...], name: str) -> tuple[Step, ...]:
    """All steps of the exam for the tasks of Teil 1, 2 and 3."""
    return (*_warmup(name), *_part1(topics[0], name), *_part2(topics[1], name), *_part3(topics[2], name))
