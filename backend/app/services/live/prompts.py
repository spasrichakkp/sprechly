"""Mira's instructions for live calls: Einfach Reden and exam practice (B1/B2, partner/coach)."""

import json

from app.content.exam_b1 import B1_EXAM_TOPICS
from app.content.exam_b2_telc import TELC
from app.content.levels import CONVERSATION_GOAL, SPEAKING_STYLE
from app.content.live_exam_prompts import (
    B1_COACH_CARD_STARTER,
    B1_COACH_DEFAULT_TOPICS,
    B1_COACH_STARTER_TOPICS,
    B1_COACH_STARTERS,
    B1_COACH_TASKS,
    B1_PARTNER_CARD_STARTER,
    B1_PARTNER_DEFAULT_TOPICS,
    B1_PARTNER_INSTRUCTIONS,
    B1_PARTNER_STARTER_TOPICS,
    B1_PARTNER_STARTERS,
    B1_TEIL1_SHEET,
    B1_TEIL2_CARDS,
    B1_TEIL3_SHEET,
    B2_COACH_STARTERS,
    B2_COACH_TASKS,
    B2_PARTNER_INSTRUCTIONS,
    B2_PARTNER_STARTERS,
    COACH_CALL_STYLE,
    COACH_INSTRUCTIONS,
    EXAM_CALL_CLOSING,
    GUIDED_DRILL_INSTRUCTIONS,
    PARTNER_CALL_STYLE,
    RECYCLE_TARGETS_RULE,
    SCRIPT_RULE,
)
from app.content.live_exam_prompts_telc import (
    B2_TELC_COACH_STARTERS,
    B2_TELC_COACH_TASKS,
    B2_TELC_PARTNER_INSTRUCTIONS,
)
from app.content.telc_b2_oral import MIRA_FULL_EXAM
from app.content.tutor_prompts import (
    CONVERSATION_STYLE_RULES,
    LIVE_MODE_GUIDANCE,
    SPOKEN_FEEDBACK_RULES,
    SPOKEN_MODE_GUIDANCE,
)
from app.core.config import settings
from app.models.mira import ExamLevel
from app.services.exam.script import build_script
from app.services.exam.topics import b2_format, b2_partner_input, b2_partner_prompt, find_item
from app.services.learner.identity import LearnerIdentity, language_name, personalize
from app.services.tutor.prompts import tone_guidance

SILENCE_MS = {"quick": 300, "balanced": 450, "patient": 850}


def realtime_session(instructions: str, silence_ms: int) -> dict:
    """An OpenAI Realtime session with Mira's instructions (also read by the other providers)."""
    return {
        "type": "realtime",
        "model": settings.MIRA_REALTIME_MODEL,
        "output_modalities": ["audio"],
        "instructions": instructions,
        "audio": {
            "input": {
                "noise_reduction": {"type": "near_field"},
                "transcription": {"model": "gpt-4o-mini-transcribe", "language": "de"},
                "turn_detection": {
                    "type": "server_vad",
                    "threshold": 0.5,
                    "prefix_padding_ms": 300,
                    "silence_duration_ms": silence_ms,
                    "create_response": True,
                    "interrupt_response": True,
                },
            },
            "output": {"voice": settings.MIRA_REALTIME_VOICE},
        },
    }


def live_session_config(
    level: str,
    language: str,
    role: str,
    pace: str,
    teaching_mode: str = "partner",
    learner_context: str = "",
    tone: str | None = None,
    exam_level: ExamLevel = ExamLevel.B1,
    learner: LearnerIdentity | None = None,
    written_corrections: bool = False,
) -> dict:
    """Mira's session for Einfach Reden. ``written_corrections`` is true where the app shows
    corrections itself (Pipecat, LiveKit): her replies are then conversation only."""
    learner = learner or LearnerIdentity()
    silence_ms = SILENCE_MS[pace]
    modes = LIVE_MODE_GUIDANCE if written_corrections else SPOKEN_MODE_GUIDANCE
    mode_guidance = modes["teacher" if teaching_mode == "teacher" else "partner"]
    reply_rules = (CONVERSATION_STYLE_RULES if written_corrections else SPOKEN_FEEDBACK_RULES).format(
        level=exam_level.value
    )
    return realtime_session(
        (
            f"You are Mira, an AI German tutor, in a live spoken conversation with {learner.name}. "
            f"{learner.prompt_line()} "
            f"Their German level is {level}. {CONVERSATION_GOAL[exam_level]} Their preferred "
            f"explanation language is {language_name(language)}. They are preparing for life and work in Germany. "
            "Speak natural, clear Hochdeutsch at their level, warmly and without exaggerated praise. "
            "Never call a sentence good, correct or perfect when it contains a mistake; react to what they said instead. "
            "Speaking as Mira, always say 'du'; use 'Sie' only when your practice role is a stranger or an official, and then consistently. "
            "Use the warm, expressive voice naturally: react with a gentle change of pitch and pace when pleased, curious, or reassuring, while staying calm and never theatrical. Vary sentence intonation; do not speak every sentence with the same flat cadence. "
            "Keep each turn to one or two short sentences, normally under 35 words. "
            "Ask exactly ONE clear question, then wait. Never answer your own question. "
            f"{reply_rules}"
            "When they struggle, give a small clue, then a sentence frame on the next attempt; "
            "only provide the worked answer if they ask or remain stuck. "
            "If asked for an explanation, give one short explanation in the requested language "
            "and return to a German practice question. Teach nouns with article and plural. "
            "Accept valid German word order and stylistic variants. If speech is unclear, ask "
            "for clarification instead of treating a transcription guess as a language mistake. "
            "Never score or certify CEFR ability from a voice transcript. "
            "No markdown, lists, stage directions, JSON, or reading translations after every reply. "
            "Remember the ongoing conversation; allow the learner to change topics. "
            f"{mode_guidance} {tone_guidance(tone)} If the learner says 'Mode 1: SprachPartner' or 'Mode 2: Lehrer', switch modes, acknowledge the change in one short sentence, and keep the selected mode for the rest of this conversation until they ask to switch again. "
            "Use their saved learning context to revisit recurring goals and weak patterns through your questions, never by listing mistakes. When they ask or reaches a natural milestone, suggest one next step and give a cautious informal level estimate based on observed examples; never describe it as an official CEFR assessment. "
            "Introduce yourself at most once. Never restart or greet again after a pause, interruption, or hearing check. "
            f"Practice context: {personalize(role, learner)}"
            + (
                f"\nPersisted learner context from previous Mira conversations:\n{learner_context[:4500]}"
                if learner_context
                else ""
            )
        ),
        silence_ms,
    )


_B1_TEIL1_TASK_SHEET = B1_TEIL1_SHEET.format(
    points="; ".join(f"{point['label']}: {point['detail']}" for point in B1_EXAM_TOPICS["1"]["prompts"])
)


def _b1_task_sheet(teil: int, topic: str | None, learner_name: str) -> str:
    """The task sheet (Teil 1), text cards (Teil 2) or situation and notes (Teil 3) of a B1 task."""
    if teil == 1:
        return _B1_TEIL1_TASK_SHEET
    item = find_item(ExamLevel.B1, teil, topic)
    if item is None:
        return ""
    if item.get("learner_card") and item.get("partner_card"):
        mine, yours = item["learner_card"], item["partner_card"]
        return B1_TEIL2_CARDS.format(
            learner=learner_name,
            learner_person=mine["person"],
            learner_text=mine["text"],
            card_name=mine["name"],
            partner_person=yours["person"],
            partner_text=yours["text"],
            partner_card_name=yours["name"],
        )
    if teil == 3 and item.get("subpoints"):
        situation = f" {item['situation']}" if item.get("situation") else ""
        return B1_TEIL3_SHEET.format(situation=situation, points="; ".join(item["subpoints"]))
    return ""


def _partner_instructions(
    level: ExamLevel, teil: int, topic: str | None, style: str, learner: LearnerIdentity
) -> str:
    if level == ExamLevel.B2 and b2_format(teil, topic) == TELC:
        return B2_TELC_PARTNER_INSTRUCTIONS.get(teil, B2_TELC_PARTNER_INSTRUCTIONS[2]).format(
            topic=topic or "das gewählte Thema",
            style=style,
            learner=learner.name,
            partner_prompt=b2_partner_prompt(topic),
        ) + SCRIPT_RULE
    if level == ExamLevel.B2:
        return B2_PARTNER_INSTRUCTIONS.get(teil, B2_PARTNER_INSTRUCTIONS[2]).format(
            topic=topic or "das gewählte Thema",
            style=style,
            learner=learner.name,
            partner_input=b2_partner_input(topic),
        ) + (SCRIPT_RULE if teil in (2, 3) else "")
    template = B1_PARTNER_INSTRUCTIONS.get(teil, B1_PARTNER_INSTRUCTIONS[3])
    instructions = template.format(topic=topic or B1_PARTNER_DEFAULT_TOPICS.get(teil, B1_PARTNER_DEFAULT_TOPICS[3]))
    return instructions + _b1_task_sheet(teil, topic, learner.name) + SCRIPT_RULE


def full_exam_instructions(topics: list[str], learner: LearnerIdentity) -> str:
    """Mira's role as candidate B in the full telc B2 oral exam; ``topics`` are Teil 1-3."""
    return MIRA_FULL_EXAM.format(
        learner=learner.name,
        partner_prompt=b2_partner_prompt(topics[0]),
        discussion=topics[1],
        planning=topics[2],
        style=SPEAKING_STYLE[ExamLevel.B2],
    ) + f"\n{learner.prompt_line()}"


def _coach_task(level: ExamLevel, teil: int, topic: str | None, learner: LearnerIdentity) -> str:
    if level == ExamLevel.B2 and b2_format(teil, topic) == TELC:
        return B2_TELC_COACH_TASKS.get(teil, "").format(
            topic=topic or "das gewählte Thema", learner=learner.name, partner_prompt=b2_partner_prompt(topic)
        )
    if level == ExamLevel.B2:
        return B2_COACH_TASKS.get(teil, "").format(
            topic=topic or "das gewählte Thema", learner=learner.name, partner_input=b2_partner_input(topic)
        )
    template = B1_COACH_TASKS.get(teil)
    if template is None:
        return "Practise one B1 speaking task at a time."
    return template.format(topic=topic or B1_COACH_DEFAULT_TOPICS.get(teil, ""))


def _recycled_targets(review_targets: list[dict[str, str]] | None) -> str:
    """The rule to recycle one open learning target, with the target records (or nothing)."""
    target_data = [
        {
            "previous_form": target.get("previous_form", "")[:300],
            "target_form": target.get("target_form", "")[:300],
            "focus": target.get("focus", "")[:120],
        }
        for target in (review_targets or [])[:3]
        if target.get("target_form", "").strip()
    ]
    return RECYCLE_TARGETS_RULE + json.dumps(target_data, ensure_ascii=False) if target_data else ""


def _coach_instructions(
    level: ExamLevel,
    teil: int,
    topic: str | None,
    style: str,
    learner: LearnerIdentity,
    review_targets: list[dict[str, str]] | None,
) -> str:
    task_guidance = _coach_task(level, teil, topic, learner)
    instructions = COACH_INSTRUCTIONS.format(
        learner=learner.name,
        exam_level=level,
        exam_teil=teil,
        task=topic or f"{level} Prüfungstraining",
        task_guidance=task_guidance or f"Practise one {level} speaking task at a time.",
        style=style,
    )
    sheet = _b1_task_sheet(teil, topic, learner.name) if level == ExamLevel.B1 else ""
    return instructions + sheet + _recycled_targets(review_targets)


def _guided_drill_instructions(guided_target: dict[str, str | int]) -> str:
    safe_target = {
        "target_id": int(guided_target.get("id", 0)),
        "previous_form": str(guided_target.get("previous_form", ""))[:240],
        "target_form": str(guided_target.get("target_form", ""))[:240],
        "focus": str(guided_target.get("focus", ""))[:120],
        "reason": str(guided_target.get("reason", ""))[:300],
    }
    return GUIDED_DRILL_INSTRUCTIONS + json.dumps(safe_target, ensure_ascii=False)


def b1_exam_session_config(
    level: str,
    language: str,
    exam_mode: str,
    exam_teil: int,
    topic: str | None,
    pace: str = "balanced",
    review_targets: list[dict[str, str]] | None = None,
    guided_target: dict[str, str | int] | None = None,
    exam_level: ExamLevel = ExamLevel.B1,
    learner: LearnerIdentity | None = None,
) -> dict:
    """Mira's session for exam practice (B1 or B2): partner, coach, or the correction drill."""
    learner = learner or LearnerIdentity()
    style = SPEAKING_STYLE[exam_level]
    if exam_mode == "teacher" and guided_target:
        instructions = _guided_drill_instructions(guided_target)
    elif exam_mode == "partner":
        instructions = _partner_instructions(exam_level, exam_teil, topic, style, learner)
    else:
        instructions = _coach_instructions(exam_level, exam_teil, topic, style, learner, review_targets)
    call_style = PARTNER_CALL_STYLE if exam_mode == "partner" else COACH_CALL_STYLE
    return realtime_session(
        f"{instructions}\n{learner.prompt_line()}\n{call_style}{EXAM_CALL_CLOSING}",
        SILENCE_MS.get(pace, 450),
    )


def exam_starter(exam_mode: str, exam_teil: int, exam_level: str, topic: str | None, learner_name: str) -> str:
    """Mira's first turn when she starts an exam practice (a bracketed stage instruction)."""
    script = build_script(exam_level, exam_teil, topic, learner_name) if exam_mode == "partner" else None
    if script:
        return script[0].cue  # the first step of the telc course
    if exam_level == "B2" and exam_mode != "partner" and b2_format(exam_teil, topic) == TELC:
        return B2_TELC_COACH_STARTERS.get(exam_teil, B2_TELC_COACH_STARTERS[3]).format(
            topic=topic or "das gewählte Thema", learner=learner_name
        )
    if exam_level == "B2":
        starters = B2_PARTNER_STARTERS if exam_mode == "partner" else B2_COACH_STARTERS
        return starters.get(exam_teil, starters[2]).format(
            topic=topic or "das gewählte Thema", learner=learner_name, partner_input=b2_partner_input(topic)
        )
    partner = exam_mode == "partner"
    card = (find_item(ExamLevel.B1, 2, topic) or {}).get("learner_card") if exam_teil == 2 else None
    if card:
        starter = B1_PARTNER_CARD_STARTER if partner else B1_COACH_CARD_STARTER
        return starter.format(learner=learner_name, topic=topic, card_name=card["name"])
    starters = B1_PARTNER_STARTERS if partner else B1_COACH_STARTERS
    defaults = B1_PARTNER_STARTER_TOPICS if partner else B1_COACH_STARTER_TOPICS
    teil = exam_teil if exam_teil in starters else 3
    return starters[teil].format(learner=learner_name, topic=topic or defaults.get(teil, ""))
