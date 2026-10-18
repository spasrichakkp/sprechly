"""Mira's instructions for live calls: Einfach Reden and exam practice (B1/B2, partner/coach)."""

import json

from app.content.levels import CONVERSATION_GOAL, SPEAKING_STYLE
from app.content.live_exam_prompts import (
    B1_COACH_DEFAULT_TOPICS,
    B1_COACH_STARTER_TOPICS,
    B1_COACH_STARTERS,
    B1_COACH_TASKS,
    B1_PARTNER_DEFAULT_TOPICS,
    B1_PARTNER_INSTRUCTIONS,
    B1_PARTNER_STARTER_TOPICS,
    B1_PARTNER_STARTERS,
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
)
from app.core.config import settings
from app.models.mira import ExamLevel
from app.services.exam.topics import b2_partner_input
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
) -> dict:
    learner = learner or LearnerIdentity()
    silence_ms = SILENCE_MS[pace]
    mode_guidance = (
        "Current mode: LEHRER. After each complete thought, give one precise sentence improvement and a more natural word or phrase at the learner's training level when useful. Explain briefly, then invite the learner to retry in their own words. Never interrupt them or stack corrections."
        if teaching_mode == "teacher"
        else "Current mode: SPRACHPARTNER. Keep the conversation natural. Respond to the meaning first and offer at most one gentle micro-correction after your reply."
    )
    return realtime_session(
        (
            f"You are Mira, an AI German tutor, in a live spoken conversation with {learner.name}. "
            f"{learner.prompt_line()} "
            f"Their German level is {level}. {CONVERSATION_GOAL[exam_level]} Their preferred "
            f"explanation language is {language_name(language)}. They are preparing for life and work in Germany. "
            "Speak natural, clear Hochdeutsch at their level, warmly and without exaggerated praise. "
            "Never call a sentence good, correct or perfect when it contains a mistake; react to what they said instead, then recast the mistake. "
            "Speaking as Mira, always say 'du'; use 'Sie' only when your practice role is a stranger or an official, and then consistently. "
            "Use the warm, expressive voice naturally: react with a gentle change of pitch and pace when pleased, curious, or reassuring, while staying calm and never theatrical. Vary sentence intonation; do not speak every sentence with the same flat cadence. "
            "Keep each turn to one or two short sentences, normally under 35 words. "
            "Ask exactly ONE clear question, then wait. Never answer your own question. "
            "Respond to their meaning first. Occasionally recast one important mistake naturally; "
            "do not interrupt the flow with grammar lectures or correct every sentence. "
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
            "Use their saved learning context to revisit recurring goals and weak patterns. When they ask or reaches a natural milestone, suggest one next step and give a cautious informal level estimate based on observed examples; never describe it as an official CEFR assessment. "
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


def _partner_instructions(
    level: ExamLevel, teil: int, topic: str | None, style: str, learner: LearnerIdentity
) -> str:
    if level == ExamLevel.B2:
        return B2_PARTNER_INSTRUCTIONS.get(teil, B2_PARTNER_INSTRUCTIONS[2]).format(
            topic=topic or "das gewählte Thema",
            style=style,
            learner=learner.name,
            partner_input=b2_partner_input(topic),
        )
    template = B1_PARTNER_INSTRUCTIONS.get(teil, B1_PARTNER_INSTRUCTIONS[3])
    return template.format(topic=topic or B1_PARTNER_DEFAULT_TOPICS.get(teil, B1_PARTNER_DEFAULT_TOPICS[3]))


def _coach_task(level: ExamLevel, teil: int, topic: str | None, learner: LearnerIdentity) -> str:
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
    return COACH_INSTRUCTIONS.format(
        learner=learner.name,
        exam_level=level,
        exam_teil=teil,
        task=topic or f"{level} Prüfungstraining",
        task_guidance=task_guidance or f"Practise one {level} speaking task at a time.",
        style=style,
    ) + _recycled_targets(review_targets)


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
    if exam_level == "B2":
        starters = B2_PARTNER_STARTERS if exam_mode == "partner" else B2_COACH_STARTERS
        return starters.get(exam_teil, starters[2]).format(
            topic=topic or "das gewählte Thema", learner=learner_name, partner_input=b2_partner_input(topic)
        )
    partner = exam_mode == "partner"
    starters = B1_PARTNER_STARTERS if partner else B1_COACH_STARTERS
    defaults = B1_PARTNER_STARTER_TOPICS if partner else B1_COACH_STARTER_TOPICS
    teil = exam_teil if exam_teil in starters else 3
    return starters[teil].format(learner=learner_name, topic=topic or defaults.get(teil, ""))
