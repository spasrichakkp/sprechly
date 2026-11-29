"""Setting up a live call: learner, settings, thread, saved context and Mira's instructions.

Every provider (Pipecat, LiveKit, OpenRouter, Gemini, OpenAI) starts a call the same
way; this module does it once. A new Einfach Reden thread is committed before its id
is handed out: transcripts are saved from other sessions and need the row to exist.
Every call runs on the learner's own OpenRouter key; without one it does not start
(``ForbiddenError`` with a German message for the browser).
"""

from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from app.content.scenarios import CURATED_SCENARIOS
from app.core.errors import NotFoundError
from app.models.mira import ExamLevel, MiraTeacherConfig
from app.models.user import User
from app.repositories import conversations as threads
from app.repositories import learning_targets as targets_repo
from app.repositories import scenarios as scenarios_repo
from app.repositories.accounts import get_user
from app.repositories.learners import get_or_create_teacher_config, get_teacher_config
from app.schemas.live import LiveStart
from app.services.bausteine.voice import goal_instructions, known_goals
from app.services.conversations import get_recent_thread_history
from app.services.exam.levels import normalize_exam_level, strip_exam_target_prefix
from app.services.learner.api_keys import openrouter_key_for, require_openrouter_key
from app.services.learner.context import build_learner_context
from app.services.learner.identity import LearnerIdentity, learner_identity
from app.services.live.prompts import (
    b1_exam_session_config,
    full_exam_instructions,
    live_session_config,
)

EVERYDAY_ROLE = "Have an everyday German conversation, starting with their day."
FREE_CONVERSATION = "free_conversation"
REVIEW_TARGETS = 3


async def scenario_role(db: AsyncSession, user_id: int, scenario_id: str) -> str | None:
    """Role text of a curated or the learner's own scenario; None for free conversation or an unknown id."""
    if scenario_id in CURATED_SCENARIOS:
        return CURATED_SCENARIOS[scenario_id]["role_description"]
    if scenario_id == FREE_CONVERSATION:
        return None
    row = await scenarios_repo.get_users_scenario(db, user_id, scenario_id)
    return row.role_description if row else None


async def exam_review_targets(db: AsyncSession, user_id: int) -> list[dict[str, str]]:
    """Open learning targets a coach may quietly recycle in a new prompt."""
    return [
        {
            "previous_form": row.original_text,
            "target_form": row.corrected_text,
            "focus": strip_exam_target_prefix(row.category),
        }
        for row in await targets_repo.oldest_open_targets(db, user_id, REVIEW_TARGETS)
    ]


@dataclass(frozen=True)
class CallSetup:
    user_id: int
    learner: LearnerIdentity
    exam_level: ExamLevel
    instructions: str
    conversation_id: int | None = None
    thread_history: list[dict[str, str]] = field(default_factory=list)
    openrouter_key: str = field(default="", repr=False)
    brick_goals: tuple[str, ...] = ()


def _with_goals(instructions: str, goals: tuple[str, ...]) -> str:
    return f"{instructions}\n\n{goal_instructions(goals)}" if goals else instructions


async def _exam_instructions(
    db: AsyncSession, user_id: int, cfg: MiraTeacherConfig, start: LiveStart, learner: LearnerIdentity, level: ExamLevel
) -> str:
    review = (
        await exam_review_targets(db, user_id)
        if start.exam_mode == "teacher" and not start.guided_target
        else []
    )
    if start.exam_mode == "partner" and level == ExamLevel.B2 and start.exam_full_topics:
        return full_exam_instructions(start.exam_full_topics, learner)
    return b1_exam_session_config(
        cfg.cefr_level,
        cfg.explanation_language,
        start.exam_mode,
        start.exam_teil,
        start.exam_topic,
        start.pace,
        review,
        start.guided_target.model_dump() if start.guided_target else None,
        exam_level=level,
        learner=learner,
    )["instructions"]


async def _learner(db: AsyncSession, user_id: int) -> User:
    user = await get_user(db, user_id)
    if user is None:
        raise NotFoundError("Learner not found.")
    return user


async def prepare_pipecat_call(db: AsyncSession, user_id: int, start: LiveStart) -> CallSetup:
    """Everything a Pipecat call needs; raises ``NotFoundError`` for a foreign thread
    and ``ForbiddenError`` when the learner has no OpenRouter key."""
    user = await _learner(db, user_id)
    openrouter_key = require_openrouter_key(user)
    cfg = await get_or_create_teacher_config(db, user.id)
    learner = learner_identity(user)
    level = start.exam_level or normalize_exam_level(cfg.exam_level)
    conversation_id: int | None = None
    history: list[dict[str, str]] = []
    learner_context = ""
    if not start.exam_teil:
        if start.conversation_id is not None:
            conversation = await threads.get_owned_conversation(db, user.id, start.conversation_id)
            if conversation is None:
                raise NotFoundError("Mira conversation not found.")
        else:
            conversation = await threads.new_conversation(db, user.id, "Gespräch mit Mira", "mira_voice")
        await db.commit()
        conversation_id = conversation.id
        learner_context = str((await build_learner_context(db, user.id, exclude_conversation_id=conversation_id))["prompt"])
        history = await get_recent_thread_history(db, user.id, conversation_id)
    goals = () if start.exam_teil else known_goals(start.brick_goals)
    if start.exam_mode in {"partner", "teacher"} and start.exam_teil:
        instructions = await _exam_instructions(db, user.id, cfg, start, learner, level)
    else:
        role = await scenario_role(db, user.id, start.scenario) or EVERYDAY_ROLE
        instructions = live_session_config(
            cfg.cefr_level,
            cfg.explanation_language,
            role,
            start.pace,
            teaching_mode=start.teaching_mode,
            learner_context=learner_context,
            tone=cfg.tone,
            exam_level=level,
            learner=learner,
            written_corrections=True,
        )["instructions"]
    return CallSetup(
        user.id, learner, level, _with_goals(instructions, goals), conversation_id, history, openrouter_key, goals
    )


async def prepare_livekit_call(db: AsyncSession, user_id: int, start: LiveStart) -> CallSetup:
    """A LiveKit call: always an Einfach Reden thread (a foreign or unknown id starts a new one)."""
    user = await _learner(db, user_id)
    openrouter_key = require_openrouter_key(user)
    cfg = await get_or_create_teacher_config(db, user.id)
    learner = learner_identity(user)
    level = start.exam_level or normalize_exam_level(cfg.exam_level)
    conversation = (
        await threads.get_owned_conversation(db, user.id, start.conversation_id)
        if start.conversation_id is not None
        else None
    )
    if conversation is None:
        conversation = await threads.new_conversation(db, user.id, "Gespräch mit Mira (LiveKit)", "mira_voice")
    # The browser may fall back to the Pipecat WebSocket using this ID while LiveKit
    # negotiates WebRTC, so persist it before returning a token that exposes the ID.
    await db.commit()
    learner_context = str((await build_learner_context(db, user.id, exclude_conversation_id=conversation.id))["prompt"])
    history = await get_recent_thread_history(db, user.id, conversation.id)
    role = await scenario_role(db, user.id, start.scenario) or EVERYDAY_ROLE
    instructions = live_session_config(
        cfg.cefr_level,
        cfg.explanation_language,
        role,
        start.pace,
        teaching_mode=start.teaching_mode,
        learner_context=learner_context,
        tone=cfg.tone,
        exam_level=level,
        learner=learner,
        written_corrections=True,
    )["instructions"]
    goals = known_goals(start.brick_goals)
    return CallSetup(
        user.id, learner, level, _with_goals(instructions, goals), conversation.id, history, openrouter_key, goals
    )


@dataclass(frozen=True)
class AudioModelCallSetup:
    user_id: int
    instructions: str
    openrouter_key: str | None = field(default=None, repr=False)


async def prepare_audio_model_call(db: AsyncSession, user_id: int, start: LiveStart) -> AudioModelCallSetup:
    """An OpenRouter or Gemini audio-model call: Mira's instructions only (no thread is saved)."""
    user = await _learner(db, user_id)
    openrouter_key = openrouter_key_for(user)
    learner = learner_identity(user)
    cfg = await get_teacher_config(db, user_id)
    explanation_language = cfg.explanation_language if cfg else "en"
    if start.exam_mode in {"partner", "teacher"} and start.exam_teil:
        session = b1_exam_session_config(
            cfg.cefr_level if cfg else "B1",
            explanation_language,
            start.exam_mode,
            start.exam_teil,
            start.exam_topic,
            "balanced",
            learner=learner,
        )
    else:
        role = await scenario_role(db, user_id, start.scenario) or EVERYDAY_ROLE
        session = live_session_config(
            cfg.cefr_level if cfg else "A2",
            explanation_language,
            role,
            "balanced",
            learner=learner,
        )
    # Release the read transaction; voice sessions should not hold database locks.
    # Note: rollback expires ORM attributes on user and cfg, so use user_id directly.
    await db.rollback()
    return AudioModelCallSetup(user_id, session["instructions"], openrouter_key)
