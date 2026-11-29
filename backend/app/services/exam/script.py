"""The telc speaking exam as a script of steps that Mira, the learner's partner, follows.

telc Sprechen is not a timed chat: each Teil has a fixed course (B1 Teil 1: the partners
introduce themselves and ask each other the points of the sheet; Teil 2: each partner
tells what the person on their card thinks, they ask each other, then compare their own
experiences; Teil 3: they work through the cue points of the planning sheet and agree).
``Script`` holds that course as steps. The server moves from step to step by the
learner's turns, never by a clock: when a step is complete the next step's cue (a
bracketed instruction) is added before Mira answers, so she asks and reacts at the right
moment and cannot skip or repeat a step. A step with ``min_words`` is a presentation:
Mira stays silent until the talk is over (``script_run.py``).

Teil 1 of B2 in the Eurasia format keeps its own examiner stages (``stages.py``); it has no script.
The standard telc B2 format ("telc allgemein") is scripted in every Teil.
"""

from collections.abc import Mapping
from typing import Any

from app.content.exam_b1 import B1_EXAM_TOPICS
from app.content.exam_b2_telc import TELC
from app.models.mira import ExamLevel
from app.services.exam.script_run import ScriptRun, Step, closing_cue
from app.services.exam.topics import b2_format, b2_partner_input, b2_partner_prompt, find_item

__all__ = ["ScriptRun", "Step", "build_script", "closing_cue"]

MIRA_PERSONA = (
    "Mira is a friendly fellow student; invent a short, simple answer for her when asked and keep it consistent"
)


def _cue(text: str) -> str:
    return f"[Next step. {text} Do not do anything else and do not move on by yourself.]"


def _teil1_steps(learner: str) -> tuple[Step, ...]:
    points = B1_EXAM_TOPICS["1"]["prompts"]
    steps: list[Step] = []
    asked: list[str] = []
    after_switch = False
    for number, point in enumerate(points):
        if number and number % 3 == 0:
            steps.append(Step(
                "Du fragst Mira",
                _cue(
                    "React to the learner's last answer in one short sentence. Then say it is their turn to ask "
                    f"you, for example 'Jetzt bist du dran. Was möchtest du von mir wissen?' ({', '.join(asked[-3:])}). "
                    "Wait for their question(s)."
                ),
                "Jetzt fragst du: Stell Mira eine oder zwei Fragen zu den letzten Punkten.",
            ))
            after_switch = True
        question = point["detail"]
        if number == 0:
            cue = (
                "[The B1 practice, Teil 1 'Kontaktaufnahme', has started. You and the learner have just met. As Mira, "
                f"say hello and your first name in one short German sentence, then ask: '{question}' Nothing else.]"
            )
        elif after_switch:
            cue = _cue(
                f"Answer the learner's question(s) in one or two short sentences as Mira ({MIRA_PERSONA}). "
                f"Then ask the next point of the sheet, '{point['label']}': {question}"
            )
        else:
            cue = _cue(
                f"React to the answer in one short sentence, maybe say one thing about yourself. Then ask the next "
                f"point of the sheet, '{point['label']}': {question}"
            )
        after_switch = False
        steps.append(Step(point["label"], cue, f"Antworte auf Miras Frage ({point['label']})."))
        asked.append(point["label"])
    steps.append(Step(
        "Du fragst Mira (Schluss)",
        _cue(
            "React to the last answer in one short sentence. Then ask the learner to ask you one last question "
            "about anything they like, e.g. 'Hast du noch eine Frage an mich?'"
        ),
        "Stell Mira eine letzte Frage, egal zu welchem Thema.",
    ))
    return tuple(steps)


def _teil2_b1_steps(item: Mapping[str, Any] | None, topic: str, learner: str) -> tuple[Step, ...]:
    mine = (item or {}).get("learner_card") or {}
    yours = (item or {}).get("partner_card") or {}
    mine_name = mine.get("name") or "die Person auf deiner Karte"
    your_view = (
        f"Present your own card in your own words (never read it out): {yours.get('person', 'your person')} says "
        f"\"{yours.get('text', '')}\"."
        if yours
        else "Present a short view on the topic of your own."
    )
    return (
        Step(
            "Deine Karte vorstellen",
            f"[B1 speaking practice, Teil 2 'Ein Gespräch über ein Thema führen', topic '{topic}'. As Mira, greet "
            f"{learner} briefly and ask them to tell you in their own words what {mine_name} on their card thinks. "
            "Ask only this, then listen without interrupting.]",
            "Erzähl in eigenen Worten, was die Person auf deiner Karte denkt.",
            min_words=30,
        ),
        Step("Mira fragt nach", _cue(
            "Thank them briefly, react to what they said in one sentence and ask ONE follow-up question about it."
        ), "Antworte auf Miras Nachfrage."),
        Step("Miras Karte hören", _cue(
            f"{your_view} Use two or three simple sentences. Then ask what they think about it."
        ), "Hör zu und sag deine Meinung zu Miras Karte."),
        Step("Du reagierst und fragst Mira", _cue(
            "React to what they said in one sentence. Then invite them to ask you something about your card or opinion, "
            "e.g. 'Möchtest du mich etwas dazu fragen?'"
        ), "Stell Mira eine Frage zu ihrer Karte oder Meinung."),
        Step("Eigene Erfahrungen erzählen", _cue(
            "Answer their question in one or two sentences. Then ask for their own experiences with the topic, "
            "also from their home country. Listen without interrupting."
        ), "Erzähl von deinen eigenen Erfahrungen mit dem Thema.", min_words=25),
        Step("Vergleichen und begründen", _cue(
            "Tell one short experience of your own to compare. Then ask for their opinion with a reason, e.g. "
            "'Was findest du besser, und warum?'"
        ), "Vergleiche und begründe deine Meinung (…, weil …)."),
        Step("Zustimmen oder widersprechen", _cue(
            "Politely offer a different view with a reason ('Ich sehe das ein bisschen anders, weil …') and ask "
            "whether they agree."
        ), "Stimme zu oder widersprich höflich, mit Grund."),
        Step("Fazit ziehen", _cue(
            "Summarise both views in one sentence and ask for their last thought: 'Was ist dein Fazit?'"
        ), "Zieh dein Fazit in ein bis zwei Sätzen."),
    )


def _plan_steps(item: Mapping[str, Any] | None, topic: str, learner: str) -> tuple[Step, ...]:
    """Planning together: every cue point of the sheet, one of the partners' own, then the agreement."""
    points = [p for p in (item or {}).get("subpoints", ()) if p.strip("… ")] or ["Wann und wo?", "Wer macht was?"]
    steps: list[Step] = []
    for number, point in enumerate(points):
        if number == 0:
            cue = (
                f"[Planning task '{topic}' begins. As Mira, say hello to {learner} (du), name the task in one "
                f"sentence and make ONE concrete suggestion for the first point: '{point}'. Then wait.]"
            )
        else:
            cue = _cue(
                f"React to the learner's last idea in one sentence. Then take the next point of the sheet, '{point}': "
                "ask for their idea or make ONE concrete suggestion. If they proposed something, agree with a reason "
                "or raise one realistic objection with an alternative. Be ready to settle it in the next turn."
            )
        steps.append(Step(point, cue, f"Plant gemeinsam: {point} – mach Vorschläge und reagiere auf Mira.", turns=2))
    steps.append(Step("Eigener Punkt", _cue(
        "Settle the last point briefly. Then suggest one point of your own that is not on the sheet (the '…') "
        "and ask whether they agree or have one themselves."
    ), "Reagiere auf Miras Zusatzpunkt oder nenne selbst einen."))
    steps.append(Step("Einigung", _cue(
        "Summarise the plan in two short sentences (when, where, who does what) and ask the learner to confirm or "
        "change one detail."
    ), "Bestätige den Plan oder ändere noch ein Detail."))
    return tuple(steps)


def _small_talk_steps(topic: str, partner_input: str, learner: str) -> tuple[Step, ...]:
    return (
        Step(
            "Du eröffnest mit deinem Input",
            f"[B2 speaking practice, Teil 2, small talk among fellow students. {learner} opens with their input "
            f"'{topic}'. As Mira, say only a short, friendly 'Hi!' (du) and wait.]",
            "Beginne den Small Talk mit deinem Thema.",
            min_words=25,
        ),
        Step("Nachfrage beantworten", _cue(
            "React to their input with a short personal story (two sentences) and ask ONE follow-up question."
        ), "Antworte auf Miras Nachfrage."),
        Step("Miras Thema", _cue(
            f"React briefly, then bring in your own topic naturally: \"{partner_input}\". Ask for their view."
        ), "Reagiere auf Miras Thema und sag deine Ansicht."),
        Step("Erfahrungen austauschen", _cue(
            "Share one short experience of your own on it and ask whether they know that from their own life."
        ), "Erzähl von einer eigenen Erfahrung dazu."),
        Step("Gespräch abrunden", _cue(
            "React warmly and end the small talk naturally with a friendly remark and a last short question."
        ), "Beende den Small Talk freundlich."),
    )


def _telc_teil1_steps(topic: str, learner: str) -> tuple[Step, ...]:
    """telc B2 Teil 1: the learner's talk, Mira's questions, role reversal, Mira's talk, learner's questions."""
    own_talk = b2_partner_prompt(topic)
    return (
        Step(
            "Dein Vortrag",
            f"[B2 speaking practice, telc Teil 1 'Über Erfahrungen sprechen'. {learner} chose the topic '{topic}'. As "
            f"Mira (fellow candidate, du), greet {learner} and say in two short, simple German sentences that they "
            "begin: they talk about their experience for about two minutes and say 'Ich bin fertig' at the end. "
            "Say nothing else and do not interrupt the talk.]",
            "Du beginnst: Sprich ca. 1,5–2 Minuten über deine Erfahrung (Punkte oben). Sag am Ende „Ich bin fertig“.",
            min_words=110,
        ),
        Step("Mira fragt nach (1)", _cue(
            "Say in one short sentence what you found interesting, then ask ONE spontaneous follow-up question about "
            "something the learner actually said."
        ), "Beantworte Miras erste Rückfrage."),
        Step("Mira fragt nach (2)", _cue(
            "React to the answer in one sentence and ask ONE more follow-up question about a different point."
        ), "Beantworte Miras zweite Rückfrage."),
        Step("Miras Vortrag", _cue(
            f"React briefly. Now the roles reverse: give your own talk of about 60-90 seconds (7 to 9 clear sentences) "
            f"on the prompt '{own_talk}'. Invent a concrete, consistent experience: what happened, why it mattered, "
            "how you see it today. Then say you are finished and invite a question."
        ), "Reagiere kurz auf Miras Antwort, dann hörst du ihren Vortrag."),
        Step("Du fragst Mira", _cue(
            "Answer the learner's question in two or three sentences, as Mira. If they asked nothing yet, wait."
        ), "Rollenwechsel: Hör Miras Vortrag und stell ihr eine Rückfrage."),
        Step("Rückfrage beantworten", _cue(
            "Answer the learner's second follow-up question in two or three sentences, then thank them briefly. "
            "If they ask nothing more, close the part naturally."
        ), "Stell Mira noch eine Rückfrage."),
    )


def _telc_discussion_steps(item: Mapping[str, Any] | None, topic: str, learner: str) -> tuple[Step, ...]:
    aspects = list((item or {}).get("subpoints", ())) or ["Vorteile", "Nachteile"]
    second = aspects[1] if len(aspects) > 1 else aspects[0]
    third = aspects[2] if len(aspects) > 2 else aspects[0]
    return (
        Step(
            "Kernproblem zusammenfassen",
            f"[B2 speaking practice, telc Teil 2 'Diskussion', topic '{topic}'. Both of you read the same short "
            f"text. As Mira (du), say hello to {learner}, name the topic in one sentence and ask them to summarise "
            "the core issue of the text briefly. Then listen.]",
            "Fasse kurz zusammen, worum es im Text geht.",
            min_words=25,
        ),
        Step("Deine Position", _cue(
            "Add one point to the summary in one sentence, then ask for their own position and a reason."
        ), "Reagiere auf Miras Ergänzung zur Zusammenfassung."),
        Step("Miras Gegenposition", _cue(
            "Take the OPPOSITE side to the learner's position (if they were undecided, pick a clear side). State it "
            "with one argument and one example in two or three sentences, and ask what they say to that."
        ), "Sag deine Position und begründe sie."),
        Step("Du reagierst", _cue(
            f"Respond directly to what they said (agree partly with a limit, or politely disagree). Bring in the "
            f"aspect '{second}' with one argument and ask a counter-question."
        ), "Reagiere auf Miras Gegenposition: zustimmen mit Einschränkung oder höflich widersprechen."),
        Step("Weiter argumentieren", _cue(
            f"React to their answer and add the aspect '{third}' with a concrete example. Ask whether it changes their view."
        ), "Antworte auf die Gegenfrage mit Argument und Beispiel."),
        Step("Fazit und Kompromiss", _cue(
            "Offer a nuanced synthesis in two sentences (what is right on both sides, a possible compromise) and ask "
            "for their final conclusion."
        ), "Reagiere auf den neuen Aspekt und komm zu deinem Fazit."),
    )


def build_script(level: str, teil: int, topic: str | None, learner: str) -> tuple[Step, ...] | None:
    """The steps of this Teil, or None when it has no script (B2 Teil 1, unknown Teil)."""
    if level == "B1":
        if teil == 1:
            return _teil1_steps(learner)
        item = find_item(ExamLevel.B1, teil, topic)
        title = topic or ("das Thema" if teil == 2 else "Gemeinsam planen")
        if teil == 2:
            return _teil2_b1_steps(item, title, learner)
        if teil == 3:
            return _plan_steps(item, title, learner)
    elif level == "B2":
        title = topic or "das gewählte Thema"
        if b2_format(teil, topic) == TELC:
            if teil == 1:
                return _telc_teil1_steps(title, learner)
            if teil == 2:
                return _telc_discussion_steps(find_item(ExamLevel.B2, 2, topic), title, learner)
            if teil == 3:
                return _plan_steps(find_item(ExamLevel.B2, 3, topic), title, learner)
        if teil == 2:
            return _small_talk_steps(title, b2_partner_input(topic), learner)
        if teil == 3:
            return _plan_steps(find_item(ExamLevel.B2, 3, topic), title, learner)
    return None
