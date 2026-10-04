"""API Router for Mira AI German Teacher."""
from __future__ import annotations
import json
import uuid
from datetime import datetime, UTC, date
from typing import Any, Literal
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, Field
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.core.database import get_db
from app.models.user import User
from app.models.flashcard import Flashcard
from app.models.study_plan import StudyPlan
from app.models.mira import (
    MiraExamSession,
    MiraLessonRecord,
    MiraMistake,
    MiraScenario,
    MiraTeacherConfig,
    MiraWhiteboardItem,
)
from app.models.chat_history import ChatHistory
from app.models.conversation import Conversation
from app.services.mira_service import (
    mira_service,
    B1_WOHNUNGSSUCHE_LESSON,
    MiraTurnResponse,
    CorrectionItem,
    HintLadder,
    CURATED_SCENARIOS,
    BoardAction
)
from app.services.flashcard_sm2 import sm2_update
from app.services.mira_pipecat import AURA2_GERMAN_VOICES, synthesize_aura2_wav
from app.services.mira_context import (
    MIRA_SOURCES,
    PLACEHOLDER_TITLES,
    build_learner_context,
    get_recent_thread_history,
)

router = APIRouter(prefix="/api/mira", tags=["mira"])


# Schemas
class LearnerProfileResponse(BaseModel):
    id: int
    name: str
    display_name: str
    native_language: str
    target_language: str
    explanation_language: str
    current_level: str
    bio: str
    learning_goals: list[str]


class LearnerProfileUpdate(BaseModel):
    display_name: str | None = None
    native_language: str | None = None
    explanation_language: str | None = None
    current_level: str | None = None
    bio: str | None = None
    learning_goals: list[str] | None = None


class TeacherConfigResponse(BaseModel):
    name: str
    tone: str
    correction_mode: str
    speaking_speed: float
    explanation_language: str
    target_language: str
    cefr_level: str
    avatar_model: str
    active_scenario_id: str = "flat_hunting"


class TeacherConfigUpdate(BaseModel):
    tone: str | None = None
    correction_mode: str | None = None
    speaking_speed: float | None = None
    explanation_language: str | None = None
    cefr_level: str | None = None
    active_scenario_id: str | None = None


class TurnRequest(BaseModel):
    user_text: str = Field(min_length=1, max_length=8000)
    mode: str = "conversation"  # "conversation", "guided_practice", "exam_simulation"
    conversation_id: int | None = None
    scenario: str | None = None
    explanation_language: str | None = None
    history: list[dict[str, str]] = Field(default_factory=list)
    openrouter_api_key: str | None = None
    openrouter_model: str | None = None


class MiraConversationSummary(BaseModel):
    id: int
    title: str
    source: str
    created_at: datetime
    updated_at: datetime
    message_count: int
    last_message: str | None = None


class MiraConversationMessages(BaseModel):
    id: int
    title: str
    source: str
    messages: list[dict[str, Any]]


class MiraConversationMessageRequest(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class MiraLearningContextResponse(BaseModel):
    level: str
    level_note: str
    message_count: int
    focus_areas: list[str]
    next_step: str


class ScenarioItem(BaseModel):
    id: str
    title: str
    category: str
    cefr_level: str
    role_description: str
    goal: str
    vocabulary_hints: list[str] = []
    is_custom: bool = False
    is_active: bool = False


class ScenarioCreate(BaseModel):
    title: str
    category: str = "custom"
    cefr_level: str = "B1"
    role_description: str
    goal: str = ""
    vocabulary_hints: list[str] = []


class WhiteboardItemCreate(BaseModel):
    id: str | None = None
    item_type: str  # sticky, sentence_bracket, drawing_path, grammar_card
    scenario_id: str = "default"
    data: dict[str, Any]
    created_by: str = "student"


class WhiteboardItemResponse(BaseModel):
    id: str
    item_type: str
    scenario_id: str
    data: dict[str, Any]
    created_by: str
    created_at: datetime
    updated_at: datetime


class WhiteboardExplainRequest(BaseModel):
    item_id: str | None = None
    content: str
    language: str = "pa"
    scenario_id: str = "default"



class ExerciseSubmitRequest(BaseModel):
    exercise_id: str
    student_answer: str


class ExerciseResult(BaseModel):
    correct: bool
    score: float
    feedback: str
    explanation: str
    mistake_logged: bool = False


class SRSReviewRequest(BaseModel):
    card_id: int
    quality: int = Field(ge=0, le=5)


async def get_or_create_sahil(db: AsyncSession) -> User:
    """Ensure Sahil's learner profile is pre-initialized in SQLite."""
    res = await db.execute(select(User).where(User.username == "sahil"))
    user = res.scalar_one_or_none()
    if not user:
        user = User(
            username="sahil",
            display_name="Sahil",
            email="sahil@mira-german.local",
            hashed_password="local_secure_hash",
            native_language="pa",  # Punjabi
            target_language="de",  # German
            bio="Software engineer preparing for life, study, and tech interviews in Germany.",
            learning_goals='["berlin_daily_life", "flat_hunting", "university", "tech_interviews"]',
            role="user",
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

        # Pre-seed UserLanguage and StudyPlan for foreign key integrity
        from app.models.user_language import UserLanguage
        user_lang = UserLanguage(
            user_id=user.id,
            target_language="de",
            is_active=True,
        )
        db.add(user_lang)
        await db.commit()
        await db.refresh(user_lang)

        study_plan = StudyPlan(
            user_id=user.id,
            user_language_id=user_lang.id,
            target_language="de",
            cefr_level="A2",
            goals=["grammar", "vocabulary", "flat_hunting"],
            duration_weeks=12,
            generated_plan={},
            is_active=True
        )
        db.add(study_plan)
        await db.commit()
        await db.refresh(study_plan)

        # Pre-seed Mira config for Sahil
        mira_cfg = MiraTeacherConfig(
            user_id=user.id,
            name="Mira",
            tone="warm_demanding",
            correction_mode="conversation",
            speaking_speed=1.0,
            explanation_language="en",
            target_language="de",
            cefr_level="A2",
            avatar_model="/static/avatars/brunette-t.glb"
        )
        db.add(mira_cfg)

        # Pre-seed core B1 vocabulary for Berlin flat hunting into flashcards
        for v in B1_WOHNUNGSSUCHE_LESSON.vocabulary[:3]:
            fc = Flashcard(
                user_id=user.id,
                study_plan_id=study_plan.id,
                word=f"{v['gender']} {v['word']}" if not v['word'].startswith(v['gender']) else v['word'],
                definition=v['translation'],
                translation=v['translation'],
                example_sentence=v['example'],
                ease_factor=2.5,
                interval=0,
                repetitions=0,
                next_review=date.today(),
            )
            db.add(fc)

        await db.commit()

    return user


@router.get("/profile", response_model=LearnerProfileResponse)
async def get_learner_profile(db: AsyncSession = Depends(get_db)):
    user = await get_or_create_sahil(db)
    cfg_res = await db.execute(select(MiraTeacherConfig).where(MiraTeacherConfig.user_id == user.id))
    cfg = cfg_res.scalar_one_or_none()
    current_level = cfg.cefr_level if cfg else "A2"

    goals: list[str] = []
    if user.learning_goals:
        try:
            goals = json.loads(user.learning_goals)
        except Exception:
            goals = ["berlin_daily_life", "flat_hunting"]

    return LearnerProfileResponse(
        id=user.id,
        name=user.username,
        display_name=user.display_name,
        native_language=user.native_language,
        target_language=user.target_language,
        explanation_language="en",
        current_level=current_level,
        bio=user.bio or "",
        learning_goals=goals
    )


@router.post("/profile", response_model=LearnerProfileResponse)
async def update_learner_profile(data: LearnerProfileUpdate, db: AsyncSession = Depends(get_db)):
    user = await get_or_create_sahil(db)
    if data.display_name is not None:
        user.display_name = data.display_name
    if data.native_language is not None:
        user.native_language = data.native_language
    if data.bio is not None:
        user.bio = data.bio
    if data.learning_goals is not None:
        user.learning_goals = json.dumps(data.learning_goals)

    if data.current_level is not None:
        cfg_res = await db.execute(select(MiraTeacherConfig).where(MiraTeacherConfig.user_id == user.id))
        cfg = cfg_res.scalar_one_or_none()
        if cfg:
            cfg.cefr_level = data.current_level

    await db.commit()
    await db.refresh(user)
    return await get_learner_profile(db)


@router.get("/character", response_model=TeacherConfigResponse)
async def get_teacher_config(db: AsyncSession = Depends(get_db)):
    user = await get_or_create_sahil(db)
    cfg_res = await db.execute(select(MiraTeacherConfig).where(MiraTeacherConfig.user_id == user.id))
    cfg = cfg_res.scalar_one_or_none()
    if not cfg:
        cfg = MiraTeacherConfig(user_id=user.id)
        db.add(cfg)
        await db.commit()
        await db.refresh(cfg)

    return TeacherConfigResponse(
        name=cfg.name,
        tone=cfg.tone,
        correction_mode=cfg.correction_mode,
        speaking_speed=cfg.speaking_speed,
        explanation_language=cfg.explanation_language,
        target_language=cfg.target_language,
        cefr_level=cfg.cefr_level,
        avatar_model=cfg.avatar_model,
        active_scenario_id=cfg.active_scenario_id
    )


@router.post("/character", response_model=TeacherConfigResponse)
async def update_teacher_config(data: TeacherConfigUpdate, db: AsyncSession = Depends(get_db)):
    user = await get_or_create_sahil(db)
    cfg_res = await db.execute(select(MiraTeacherConfig).where(MiraTeacherConfig.user_id == user.id))
    cfg = cfg_res.scalar_one_or_none()
    if not cfg:
        cfg = MiraTeacherConfig(user_id=user.id)
        db.add(cfg)

    if data.tone is not None:
        cfg.tone = data.tone
    if data.correction_mode is not None:
        cfg.correction_mode = data.correction_mode
    if data.speaking_speed is not None:
        cfg.speaking_speed = data.speaking_speed
    if data.explanation_language is not None:
        cfg.explanation_language = data.explanation_language
    if data.cefr_level is not None:
        cfg.cefr_level = data.cefr_level
    if data.active_scenario_id is not None:
        cfg.active_scenario_id = data.active_scenario_id

    cfg.updated_at = datetime.now(UTC).replace(tzinfo=None)
    await db.commit()
    await db.refresh(cfg)

    return TeacherConfigResponse(
        name=cfg.name,
        tone=cfg.tone,
        correction_mode=cfg.correction_mode,
        speaking_speed=cfg.speaking_speed,
        explanation_language=cfg.explanation_language,
        target_language=cfg.target_language,
        cefr_level=cfg.cefr_level,
        avatar_model=cfg.avatar_model,
        active_scenario_id=cfg.active_scenario_id
    )


def _mira_title(text: str, fallback: str = "Gespräch mit Mira") -> str:
    return " ".join(text.split())[:60].strip() or fallback


@router.get("/conversations", response_model=list[MiraConversationSummary])
async def list_mira_conversations(db: AsyncSession = Depends(get_db)):
    """Return all persistent Einfach Reden threads for the local learner."""
    user = await get_or_create_sahil(db)
    result = await db.scalars(
        select(Conversation)
        .where(Conversation.user_id == user.id, Conversation.source.in_(MIRA_SOURCES))
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
    )
    conversations = list(result.all())
    if not conversations:
        return []

    messages = await db.execute(
        select(ChatHistory.conversation_id, ChatHistory.role, ChatHistory.content)
        .where(
            ChatHistory.conversation_id.in_([item.id for item in conversations]),
            ChatHistory.user_id == user.id,
        )
        .order_by(ChatHistory.id.desc())
    )
    summaries: dict[int, dict[str, Any]] = {}
    for conversation_id, role, content in messages.all():
        summary = summaries.setdefault(
            conversation_id, {"message_count": 0, "last_message": None, "first_user": None}
        )
        summary["message_count"] += 1
        if summary["last_message"] is None and content:
            summary["last_message"] = content[:180]
        if role == "user" and content:
            summary["first_user"] = content  # rows are newest-first; the last seen is the first

    # A call that ended before anyone spoke is not a conversation worth listing.
    return [
        MiraConversationSummary(
            id=item.id,
            # Threads saved before titles were set still show what the learner said first.
            title=(
                _mira_title(summaries[item.id]["first_user"] or "", item.title)
                if item.title in PLACEHOLDER_TITLES
                else item.title
            ),
            source=item.source,
            created_at=item.created_at,
            updated_at=item.updated_at,
            message_count=summaries[item.id]["message_count"],
            last_message=summaries[item.id]["last_message"],
        )
        for item in conversations
        if item.id in summaries
    ]


@router.get("/conversations/{conversation_id}", response_model=MiraConversationMessages)
async def get_mira_conversation(conversation_id: int, db: AsyncSession = Depends(get_db)):
    user = await get_or_create_sahil(db)
    conversation = await db.get(Conversation, conversation_id)
    if (
        not conversation
        or conversation.user_id != user.id
        or conversation.source not in MIRA_SOURCES
    ):
        raise HTTPException(status_code=404, detail="Mira conversation not found")
    result = await db.execute(
        select(ChatHistory)
        .where(
            ChatHistory.user_id == user.id,
            ChatHistory.conversation_id == conversation_id,
        )
        .order_by(ChatHistory.created_at.asc(), ChatHistory.id.asc())
    )
    return MiraConversationMessages(
        id=conversation.id,
        title=conversation.title,
        source=conversation.source,
        messages=[
            {"role": item.role, "content": item.content, "created_at": item.created_at}
            for item in result.scalars().all()
        ],
    )


@router.post("/conversations/{conversation_id}/messages", status_code=201)
async def save_mira_conversation_message(
    conversation_id: int,
    data: MiraConversationMessageRequest,
    db: AsyncSession = Depends(get_db),
):
    """Persist final live-voice transcript turns without retaining audio."""
    user = await get_or_create_sahil(db)
    conversation = await db.get(Conversation, conversation_id)
    if (
        not conversation
        or conversation.user_id != user.id
        or conversation.source not in MIRA_SOURCES
    ):
        raise HTTPException(status_code=404, detail="Mira conversation not found")
    content = data.content.strip()
    if not content:
        raise HTTPException(status_code=422, detail="Message cannot be blank")
    db.add(
        ChatHistory(
            user_id=user.id,
            conversation_id=conversation.id,
            role=data.role,
            content=content,
            target_language="de",
        )
    )
    if data.role == "user" and conversation.title in PLACEHOLDER_TITLES:
        conversation.title = _mira_title(content)
    conversation.updated_at = datetime.now(UTC).replace(tzinfo=None)
    await db.commit()
    return {"saved": True}


@router.get("/learning-context", response_model=MiraLearningContextResponse)
async def get_mira_learning_context(db: AsyncSession = Depends(get_db)):
    user = await get_or_create_sahil(db)
    context = await build_learner_context(db, user.id)
    return MiraLearningContextResponse(
        level=str(context["level"]),
        level_note="Vorläufiges Übungsniveau aus deinem Profil; keine offizielle CEFR-Bescheinigung.",
        message_count=int(context["message_count"]),
        focus_areas=list(context["focus_areas"]),
        next_step=str(context["next_step"]),
    )


@router.post("/turn", response_model=MiraTurnResponse)
async def submit_turn(data: TurnRequest, db: AsyncSession = Depends(get_db)):
    user = await get_or_create_sahil(db)
    cfg_res = await db.execute(select(MiraTeacherConfig).where(MiraTeacherConfig.user_id == user.id))
    cfg = cfg_res.scalar_one_or_none()

    user_text = data.user_text.strip()
    if data.conversation_id is not None:
        conversation = await db.get(Conversation, data.conversation_id)
        if (
            not conversation
            or conversation.user_id != user.id
            or conversation.source not in MIRA_SOURCES
        ):
            raise HTTPException(status_code=404, detail="Mira conversation not found")
    else:
        conversation = Conversation(
            user_id=user.id,
            title=_mira_title(user_text),
            source="mira_text",
            target_language="de",
        )
        db.add(conversation)
        await db.flush()

    thread_history = await get_recent_thread_history(db, user.id, conversation.id)
    learner_context = await build_learner_context(
        db, user.id, exclude_conversation_id=conversation.id
    )

    active_mode = data.mode or (cfg.correction_mode if cfg else "conversation")
    if active_mode in {"teacher", "lehrer"}:
        active_mode = "guided_practice"
    elif active_mode in {"partner", "sprachpartner"}:
        active_mode = "conversation"
    sahil_level = cfg.cefr_level if cfg else "B1"
    tone = cfg.tone if cfg else "warm_demanding"
    active_scenario_id = data.scenario or (cfg.active_scenario_id if cfg else "flat_hunting")
    exp_lang = data.explanation_language or (cfg.explanation_language if cfg else "en")

    # Fetch custom scenario details if exists in DB
    scenario_details = None
    if active_scenario_id not in CURATED_SCENARIOS:
        sc_res = await db.execute(select(MiraScenario).where(MiraScenario.id == active_scenario_id))
        sc_db = sc_res.scalar_one_or_none()
        if sc_db:
            try:
                vocab = json.loads(sc_db.vocabulary_hints) if sc_db.vocabulary_hints else []
            except Exception:
                vocab = []
            scenario_details = {
                "id": sc_db.id,
                "title": sc_db.title,
                "category": sc_db.category,
                "cefr_level": sc_db.cefr_level,
                "role_description": sc_db.role_description,
                "goal": sc_db.goal,
                "vocabulary_hints": vocab
            }

    response = await mira_service.generate_turn(
        user_text=user_text,
        mode=active_mode,
        scenario=active_scenario_id,
        scenario_details=scenario_details,
        sahil_level=sahil_level,
        character_tone=tone,
        explanation_language=exp_lang,
        history=thread_history,
        learner_context=str(learner_context["prompt"]),
        openrouter_api_key=data.openrouter_api_key,
        openrouter_model=data.openrouter_model
    )

    # Persist any detected corrections into Mistake Notebook
    for corr in response.corrections:
        mistake = MiraMistake(
            user_id=user.id,
            original_text=corr.original,
            corrected_text=corr.corrected,
            category=corr.category,
            reason_english=corr.reason,
            retry_prompt=corr.retry_question,
            mastered=False
        )
        db.add(mistake)

    # Persist any teacher board actions onto user's whiteboard
    now = datetime.now(UTC).replace(tzinfo=None)
    for ba in response.board_actions:
        b_id = f"wb-{uuid.uuid4().hex[:10]}"
        b_item = MiraWhiteboardItem(
            id=b_id,
            user_id=user.id,
            scenario_id=active_scenario_id,
            item_type=ba.action.replace("create_", ""),
            data_json=json.dumps({
                "x": ba.x,
                "y": ba.y,
                "color": ba.color,
                "title": ba.title,
                "text": ba.text,
                "bracket_data": ba.bracket_data
            }),
            created_by="mira",
            created_at=now,
            updated_at=now
        )
        db.add(b_item)

    db.add_all(
        [
            ChatHistory(
                user_id=user.id,
                conversation_id=conversation.id,
                role="user",
                content=user_text,
                target_language="de",
            ),
            ChatHistory(
                user_id=user.id,
                conversation_id=conversation.id,
                role="assistant",
                content=response.german_text,
                target_language="de",
            ),
        ]
    )
    if conversation.title == "Gespräch mit Mira":
        conversation.title = _mira_title(user_text)
    conversation.updated_at = now
    response.conversation_id = conversation.id
    await db.commit()

    return response


@router.get("/lesson")
async def get_current_lesson():
    """Return the structured B1 Wohnungssuche lesson with hint ladder exercises."""
    return B1_WOHNUNGSSUCHE_LESSON.model_dump()


@router.post("/exercise", response_model=ExerciseResult)
async def submit_exercise_answer(data: ExerciseSubmitRequest, db: AsyncSession = Depends(get_db)):
    user = await get_or_create_sahil(db)

    # Find exercise
    exercise = next((ex for ex in B1_WOHNUNGSSUCHE_LESSON.exercises if ex.id == data.exercise_id), None)
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")

    student_ans = data.student_answer.strip().lower()
    correct_ans = exercise.correct_answer.strip().lower()

    is_correct = student_ans == correct_ans or (student_ans in correct_ans and len(student_ans) > 3)

    score = 1.0 if is_correct else 0.0
    feedback = "Richtig! Ausgezeichnet gemacht." if is_correct else f"Noch nicht ganz richtig. Richtige Antwort: '{exercise.correct_answer}'."

    mistake_logged = False
    if not is_correct:
        mistake = MiraMistake(
            user_id=user.id,
            original_text=data.student_answer,
            corrected_text=exercise.correct_answer,
            category=exercise.target_skill,
            reason_english=exercise.explanation,
            retry_prompt=f"Wiederhole die richtige Formulierung: {exercise.correct_answer}",
            mastered=False
        )
        db.add(mistake)
        mistake_logged = True
        await db.commit()

    return ExerciseResult(
        correct=is_correct,
        score=score,
        feedback=feedback,
        explanation=exercise.explanation,
        mistake_logged=mistake_logged
    )


@router.get("/srs/due")
async def get_due_srs_items(db: AsyncSession = Depends(get_db)):
    """Return flashcards and mistakes due for spaced repetition review."""
    user = await get_or_create_sahil(db)
    today = date.today()

    # Query due flashcards
    fc_res = await db.execute(
        select(Flashcard).where(
            Flashcard.user_id == user.id,
            Flashcard.next_review <= today
        )
    )
    cards = fc_res.scalars().all()

    # Query recent unmastered mistakes
    mistakes_res = await db.execute(
        select(MiraMistake).where(
            MiraMistake.user_id == user.id,
            MiraMistake.mastered.is_(False)
        ).limit(10)
    )
    mistakes = mistakes_res.scalars().all()

    return {
        "due_count": len(cards),
        "cards": [
            {
                "id": c.id,
                "word": c.word,
                "definition": c.definition,
                "example": c.example_sentence,
                "repetitions": c.repetitions,
                "interval": c.interval,
                "ease_factor": c.ease_factor,
                "next_review": str(c.next_review)
            }
            for c in cards
        ],
        "mistakes": [
            {
                "id": m.id,
                "original": m.original_text,
                "corrected": m.corrected_text,
                "category": m.category,
                "reason": m.reason_english,
                "retry_prompt": m.retry_prompt,
                "created_at": m.created_at.isoformat()
            }
            for m in mistakes
        ]
    }


@router.post("/srs/review")
async def review_srs_card(data: SRSReviewRequest, db: AsyncSession = Depends(get_db)):
    """Grade a flashcard with SM-2 algorithm."""
    card = await db.get(Flashcard, data.card_id)
    if not card:
        raise HTTPException(status_code=404, detail="Flashcard not found")

    # Apply SuperMemo SM-2 calculation
    sm2_update(card, quality=data.quality)
    await db.commit()
    await db.refresh(card)

    return {
        "id": card.id,
        "word": card.word,
        "interval": card.interval,
        "repetitions": card.repetitions,
        "ease_factor": card.ease_factor,
        "next_review": str(card.next_review)
    }


@router.get("/export")
async def export_learning_data(db: AsyncSession = Depends(get_db)):
    """Full export of user profile, flashcards, mistakes, and progress as JSON."""
    user = await get_or_create_sahil(db)
    cards_res = await db.execute(select(Flashcard).where(Flashcard.user_id == user.id))
    mistakes_res = await db.execute(select(MiraMistake).where(MiraMistake.user_id == user.id))
    threads = (
        await db.scalars(
            select(Conversation)
            .where(Conversation.user_id == user.id, Conversation.source.in_(MIRA_SOURCES))
            .order_by(Conversation.created_at)
        )
    ).all()
    thread_messages = (
        await db.execute(
            select(ChatHistory)
            .where(
                ChatHistory.user_id == user.id,
                ChatHistory.conversation_id.in_([t.id for t in threads] or [-1]),
            )
            .order_by(ChatHistory.created_at, ChatHistory.id)
        )
    ).scalars().all()
    exam_rounds = (
        await db.scalars(
            select(MiraExamSession)
            .where(MiraExamSession.user_id == user.id)
            .order_by(MiraExamSession.started_at)
        )
    ).all()

    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "learner": {
            "name": user.username,
            "display_name": user.display_name,
            "native_language": user.native_language,
            "target_language": user.target_language,
            "bio": user.bio,
            "goals": json.loads(user.learning_goals) if user.learning_goals else []
        },
        "flashcards": [
            {
                "word": c.word,
                "definition": c.definition,
                "example": c.example_sentence,
                "repetitions": c.repetitions,
                "interval": c.interval,
                "ease_factor": c.ease_factor,
                "next_review": str(c.next_review)
            }
            for c in cards_res.scalars().all()
        ],
        "mistakes_notebook": [
            {
                "original": m.original_text,
                "corrected": m.corrected_text,
                "category": m.category,
                "reason": m.reason_english,
                "mastered": m.mastered
            }
            for m in mistakes_res.scalars().all()
        ],
        "conversations": [
            {
                "id": t.id,
                "title": t.title,
                "channel": t.source,
                "created_at": str(t.created_at),
                "messages": [
                    {"role": m.role, "content": m.content, "created_at": str(m.created_at)}
                    for m in thread_messages
                    if m.conversation_id == t.id
                ],
            }
            for t in threads
        ],
        "b1_practice_rounds": [
            {
                "id": r.id,
                "round_number": r.round_number,
                "teil": r.teil,
                "mode": r.mode.value,
                "topic_title": r.topic_title,
                "status": r.status.value,
                "report_id": r.report_id,
                "started_at": str(r.started_at),
                "ended_at": str(r.ended_at),
                "turns": json.loads(r.turns_json or "[]"),
            }
            for r in exam_rounds
        ],
    }


@router.post("/reset")
async def reset_learning_data(db: AsyncSession = Depends(get_db)):
    """Reset learning state and restart Sahil's learning profile."""
    user = await get_or_create_sahil(db)
    await db.execute(delete(Flashcard).where(Flashcard.user_id == user.id))
    await db.execute(delete(MiraMistake).where(MiraMistake.user_id == user.id))
    await db.execute(delete(MiraLessonRecord).where(MiraLessonRecord.user_id == user.id))
    await db.commit()

    # Re-seed fresh B1 flashcards
    for v in B1_WOHNUNGSSUCHE_LESSON.vocabulary[:3]:
        fc = Flashcard(
            user_id=user.id,
            study_plan_id=1,
            word=v['word'],
            definition=v['translation'],
            translation=v['translation'],
            example_sentence=v['example'],
            ease_factor=2.5,
            interval=0,
            repetitions=0,
            next_review=date.today(),
        )
        db.add(fc)

    await db.commit()
    return {"message": "Learning state successfully reset to initial defaults."}


@router.get("/tts")
async def get_mira_neural_tts(
    text: str, 
    voice: str = "de-DE-SeraphinaMultilingualNeural", 
    rate: str = "+0%",
    volume: str = "+25%",
    pitch: str = "+0Hz"
):
    """
    Generate ultra-smooth, natural, expressive German speech using Microsoft Neural voices.
    Default: 'de-DE-SeraphinaMultilingualNeural' (expressive, natural female voice with multilingual capability).
    Alternatives: 'de-DE-KatjaNeural' (warm pedagogical tone), 'de-DE-AmalaNeural' (crisp, modern),
                  'de-DE-FlorianMultilingualNeural' (clear male voice).
    """
    from fastapi.responses import Response
    import json
    try:
        import edge_tts
        clean_text = text.replace("*", "").replace("#", "").strip()
        if not clean_text:
            return Response(content=b"", media_type="audio/mpeg")

        if voice in AURA2_GERMAN_VOICES:
            # Same voice and loudness as the live Pipecat call.
            return Response(
                content=await synthesize_aura2_wav(clean_text, voice),
                media_type="audio/wav",
                headers={"Cache-Control": "public, max-age=86400", "X-Sentence-Boundaries": "[]"},
            )

        communicate = edge_tts.Communicate(clean_text, voice, rate=rate, volume=volume, pitch=pitch)
        audio_bytes = bytearray()
        sentence_boundaries = []

        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_bytes.extend(chunk["data"])
            elif chunk["type"] == "SentenceBoundary":
                sentence_boundaries.append({
                    "offset_ms": round(chunk["offset"] / 10000, 1),
                    "duration_ms": round(chunk["duration"] / 10000, 1),
                    "text": chunk.get("text", "")
                })

        headers = {
            "Cache-Control": "public, max-age=86400",
            "X-Sentence-Boundaries": json.dumps(sentence_boundaries)
        }

        return Response(
            content=bytes(audio_bytes),
            media_type="audio/mpeg",
            headers=headers
        )
    except Exception as e:
        logger.error(f"TTS generation error: {e}")
        raise HTTPException(status_code=500, detail=f"TTS generation failed: {str(e)}")


# --- SCENARIOS ENDPOINTS ---
@router.get("/scenarios", response_model=list[ScenarioItem])
async def list_scenarios(db: AsyncSession = Depends(get_db)):
    user = await get_or_create_sahil(db)
    cfg_res = await db.execute(select(MiraTeacherConfig).where(MiraTeacherConfig.user_id == user.id))
    cfg = cfg_res.scalar_one_or_none()
    active_id = cfg.active_scenario_id if cfg else "flat_hunting"

    results: list[ScenarioItem] = []
    # Curated scenarios
    for sid, sc in CURATED_SCENARIOS.items():
        results.append(
            ScenarioItem(
                id=sc["id"],
                title=sc["title"],
                category=sc["category"],
                cefr_level=sc["cefr_level"],
                role_description=sc["role_description"],
                goal=sc["goal"],
                vocabulary_hints=sc.get("vocabulary_hints", []),
                is_custom=False,
                is_active=(sc["id"] == active_id)
            )
        )

    # Custom scenarios from DB
    custom_res = await db.execute(
        select(MiraScenario).where(MiraScenario.user_id == user.id).order_by(MiraScenario.created_at.desc())
    )
    custom_list = custom_res.scalars().all()
    for cs in custom_list:
        try:
            vocab = json.loads(cs.vocabulary_hints) if cs.vocabulary_hints else []
        except Exception:
            vocab = []
        results.append(
            ScenarioItem(
                id=cs.id,
                title=cs.title,
                category=cs.category,
                cefr_level=cs.cefr_level,
                role_description=cs.role_description,
                goal=cs.goal,
                vocabulary_hints=vocab,
                is_custom=True,
                is_active=(cs.id == active_id)
            )
        )
    return results


@router.post("/scenarios", response_model=ScenarioItem)
async def create_custom_scenario(data: ScenarioCreate, db: AsyncSession = Depends(get_db)):
    user = await get_or_create_sahil(db)
    scenario_id = f"custom-{uuid.uuid4().hex[:8]}"
    sc = MiraScenario(
        id=scenario_id,
        user_id=user.id,
        title=data.title,
        category=data.category,
        cefr_level=data.cefr_level,
        role_description=data.role_description,
        goal=data.goal,
        vocabulary_hints=json.dumps(data.vocabulary_hints),
        is_custom=True
    )
    db.add(sc)

    # Set as active scenario
    cfg_res = await db.execute(select(MiraTeacherConfig).where(MiraTeacherConfig.user_id == user.id))
    cfg = cfg_res.scalar_one_or_none()
    if cfg:
        cfg.active_scenario_id = scenario_id

    await db.commit()
    await db.refresh(sc)

    return ScenarioItem(
        id=sc.id,
        title=sc.title,
        category=sc.category,
        cefr_level=sc.cefr_level,
        role_description=sc.role_description,
        goal=sc.goal,
        vocabulary_hints=data.vocabulary_hints,
        is_custom=True,
        is_active=True
    )


@router.post("/scenarios/select/{scenario_id}")
async def select_active_scenario(scenario_id: str, db: AsyncSession = Depends(get_db)):
    user = await get_or_create_sahil(db)
    cfg_res = await db.execute(select(MiraTeacherConfig).where(MiraTeacherConfig.user_id == user.id))
    cfg = cfg_res.scalar_one_or_none()
    if not cfg:
        cfg = MiraTeacherConfig(user_id=user.id)
        db.add(cfg)

    cfg.active_scenario_id = scenario_id
    cfg.updated_at = datetime.now(UTC).replace(tzinfo=None)
    await db.commit()
    return {"status": "ok", "active_scenario_id": scenario_id}


@router.delete("/scenarios/{scenario_id}")
async def delete_custom_scenario(scenario_id: str, db: AsyncSession = Depends(get_db)):
    user = await get_or_create_sahil(db)
    res = await db.execute(
        select(MiraScenario).where(MiraScenario.id == scenario_id, MiraScenario.user_id == user.id)
    )
    sc = res.scalar_one_or_none()
    if not sc:
        raise HTTPException(status_code=404, detail="Scenario not found or not custom")

    await db.delete(sc)

    cfg_res = await db.execute(select(MiraTeacherConfig).where(MiraTeacherConfig.user_id == user.id))
    cfg = cfg_res.scalar_one_or_none()
    if cfg and cfg.active_scenario_id == scenario_id:
        cfg.active_scenario_id = "flat_hunting"

    await db.commit()
    return {"status": "deleted", "id": scenario_id}


# --- WHITEBOARD (MIRO-STYLE CANVAS) ENDPOINTS ---
@router.get("/whiteboard", response_model=list[WhiteboardItemResponse])
async def get_whiteboard_items(scenario_id: str | None = None, db: AsyncSession = Depends(get_db)):
    user = await get_or_create_sahil(db)
    stmt = select(MiraWhiteboardItem).where(MiraWhiteboardItem.user_id == user.id)
    if scenario_id:
        stmt = stmt.where(MiraWhiteboardItem.scenario_id == scenario_id)
    stmt = stmt.order_by(MiraWhiteboardItem.created_at.asc())
    res = await db.execute(stmt)
    items = res.scalars().all()

    output: list[WhiteboardItemResponse] = []
    for it in items:
        try:
            parsed_data = json.loads(it.data_json)
        except Exception:
            parsed_data = {}
        output.append(
            WhiteboardItemResponse(
                id=it.id,
                item_type=it.item_type,
                scenario_id=it.scenario_id,
                data=parsed_data,
                created_by=it.created_by,
                created_at=it.created_at,
                updated_at=it.updated_at
            )
        )
    return output


@router.post("/whiteboard/item", response_model=WhiteboardItemResponse)
async def save_whiteboard_item(data: WhiteboardItemCreate, db: AsyncSession = Depends(get_db)):
    user = await get_or_create_sahil(db)
    item_id = data.id or f"wb-{uuid.uuid4().hex[:10]}"

    existing = await db.execute(
        select(MiraWhiteboardItem).where(MiraWhiteboardItem.id == item_id, MiraWhiteboardItem.user_id == user.id)
    )
    it = existing.scalar_one_or_none()
    now = datetime.now(UTC).replace(tzinfo=None)

    if it:
        it.item_type = data.item_type
        it.scenario_id = data.scenario_id
        it.data_json = json.dumps(data.data)
        it.updated_at = now
    else:
        it = MiraWhiteboardItem(
            id=item_id,
            user_id=user.id,
            scenario_id=data.scenario_id,
            item_type=data.item_type,
            data_json=json.dumps(data.data),
            created_by=data.created_by,
            created_at=now,
            updated_at=now
        )
        db.add(it)

    await db.commit()
    await db.refresh(it)

    return WhiteboardItemResponse(
        id=it.id,
        item_type=it.item_type,
        scenario_id=it.scenario_id,
        data=data.data,
        created_by=it.created_by,
        created_at=it.created_at,
        updated_at=it.updated_at
    )


@router.delete("/whiteboard/item/{item_id}")
async def delete_whiteboard_item(item_id: str, db: AsyncSession = Depends(get_db)):
    user = await get_or_create_sahil(db)
    existing = await db.execute(
        select(MiraWhiteboardItem).where(MiraWhiteboardItem.id == item_id, MiraWhiteboardItem.user_id == user.id)
    )
    it = existing.scalar_one_or_none()
    if not it:
        raise HTTPException(status_code=404, detail="Whiteboard item not found")

    await db.delete(it)
    await db.commit()
    return {"status": "deleted", "id": item_id}


@router.delete("/whiteboard/clear")
async def clear_whiteboard(scenario_id: str | None = None, db: AsyncSession = Depends(get_db)):
    user = await get_or_create_sahil(db)
    stmt = delete(MiraWhiteboardItem).where(MiraWhiteboardItem.user_id == user.id)
    if scenario_id:
        stmt = stmt.where(MiraWhiteboardItem.scenario_id == scenario_id)
    await db.execute(stmt)
    await db.commit()
    return {"status": "cleared"}


@router.post("/whiteboard/explain", response_model=MiraTurnResponse)
async def explain_whiteboard_item(data: WhiteboardExplainRequest, db: AsyncSession = Depends(get_db)):
    """Student clicks 'Ask Mira about this' on a sticky note or sentence bracket on the board."""
    user = await get_or_create_sahil(db)
    cfg_res = await db.execute(select(MiraTeacherConfig).where(MiraTeacherConfig.user_id == user.id))
    cfg = cfg_res.scalar_one_or_none()

    active_scenario_id = data.scenario_id or (cfg.active_scenario_id if cfg else "flat_hunting")
    sahil_level = cfg.cefr_level if cfg else "B1"
    tone = cfg.tone if cfg else "warm_demanding"
    lang = data.language or (cfg.explanation_language if cfg else "pa")

    prompt = f"Erkläre mir bitte diesen Inhalt von meiner Tafel: '{data.content}'"

    response = await mira_service.generate_turn(
        user_text=prompt,
        mode="guided_practice",
        scenario=active_scenario_id,
        sahil_level=sahil_level,
        character_tone=tone,
        explanation_language=lang
    )

    # Save any new board actions produced by Mira
    now = datetime.now(UTC).replace(tzinfo=None)
    for ba in response.board_actions:
        new_id = f"wb-{uuid.uuid4().hex[:10]}"
        b_item = MiraWhiteboardItem(
            id=new_id,
            user_id=user.id,
            scenario_id=active_scenario_id,
            item_type=ba.action.replace("create_", ""),
            data_json=json.dumps({
                "x": ba.x,
                "y": ba.y,
                "color": ba.color,
                "title": ba.title,
                "text": ba.text,
                "bracket_data": ba.bracket_data
            }),
            created_by="mira",
            created_at=now,
            updated_at=now
        )
        db.add(b_item)

    await db.commit()
    return response


@router.websocket("/ws")
async def mira_websocket(websocket: WebSocket, db: AsyncSession = Depends(get_db)):
    """
    WebSocket endpoint for real-time streaming communication and avatar state synchronization.
    Broadcasts state: 'idle' | 'listening' | 'thinking' | 'speaking'.
    """
    await websocket.accept()
    try:
        # Initial greeting
        await websocket.send_json({
            "type": "status",
            "state": "idle",
            "message": "Connected to Mira."
        })

        while True:
            data = await websocket.receive_json()
            event_type = data.get("type", "")

            if event_type == "state_change":
                # Real-time state change from client (e.g. mic pressed -> listening)
                state = data.get("state", "idle")
                await websocket.send_json({
                    "type": "status",
                    "state": state
                })

            elif event_type == "user_utterance":
                text = data.get("text", "")
                mode = data.get("mode", "conversation")

                # Transition to thinking
                await websocket.send_json({
                    "type": "status",
                    "state": "thinking"
                })

                # Process turn
                res = await mira_service.generate_turn(
                    user_text=text,
                    mode=mode,
                    scenario="flat_hunting"
                )

                # Transition to speaking and return response
                await websocket.send_json({
                    "type": "turn_response",
                    "state": "speaking",
                    "german_text": res.german_text,
                    "english_translation": res.english_translation,
                    "avatar_mood": res.avatar_mood,
                    "corrections": [c.model_dump() for c in res.corrections]
                })

    except WebSocketDisconnect:
        logger.info("Mira WebSocket client disconnected.")
    except Exception as err:
        logger.error(f"Error in Mira WebSocket: {err}")
