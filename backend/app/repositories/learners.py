"""Learners and Mira's teaching settings for them.

Every account gets its starter data when it is created (``create_learner``): a study
plan, Mira's teaching settings and three starter review cards. ``get_or_create_learner``
is the learner from before accounts existed ("sahil", seeded as "Sahil" / Punjabi);
an admin can claim it with ``scripts/sprechly-admin.sh create-admin --username sahil``
so its history stays. Tests use it as their default learner.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.content.lessons import B1_WOHNUNGSSUCHE_LESSON
from app.models.auth import UserRole
from app.models.flashcard import Flashcard
from app.models.mira import MiraTeacherConfig
from app.models.study_plan import StudyPlan
from app.models.user import User
from app.models.user_language import UserLanguage

LOCAL_USERNAME = "sahil"
# Never a valid hash (see ``services/auth/credentials``): the pre-login learner cannot log in until an admin sets a password.
NO_PASSWORD = "!"  # noqa: S105 - a marker, not a password


async def get_or_create_learner(db: AsyncSession) -> User:
    """The pre-login local learner, created with their starter data on first use."""
    user = await db.scalar(select(User).where(User.username == LOCAL_USERNAME))
    if user is not None:
        return user
    return await create_learner(
        db,
        username=LOCAL_USERNAME,
        display_name="Sahil",
        native_language="pa",  # Punjabi
        hashed_password=NO_PASSWORD,
        bio="Software engineer preparing for life, study, and tech interviews in Germany.",
        learning_goals='["berlin_daily_life", "flat_hunting", "university", "tech_interviews"]',
    )


async def create_learner(
    db: AsyncSession,
    *,
    username: str,
    display_name: str,
    native_language: str,
    hashed_password: str,
    role: UserRole = UserRole.USER,
    invite_id: int | None = None,
    bio: str | None = None,
    learning_goals: str | None = '["flat_hunting", "university"]',
) -> User:
    """A new learner with their starter data, committed."""
    user = User(
        username=username,
        display_name=display_name,
        email=None,
        hashed_password=hashed_password,
        native_language=native_language,
        target_language="de",  # German
        bio=bio,
        learning_goals=learning_goals,
        role=role.value,
        is_active=True,
        is_verified=True,
        invite_id=invite_id,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    # UserLanguage and StudyPlan keep the foreign keys of flashcards valid.
    user_lang = UserLanguage(user_id=user.id, target_language="de", is_active=True)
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
        is_active=True,
    )
    db.add(study_plan)
    await db.commit()
    await db.refresh(study_plan)

    db.add(
        MiraTeacherConfig(
            user_id=user.id,
            name="Mira",
            tone="warm_demanding",
            correction_mode="conversation",
            speaking_speed=1.0,
            explanation_language="en",
            target_language="de",
            cefr_level="A2",
            avatar_model="/static/avatars/brunette-t.glb",
        )
    )
    # Core B1 vocabulary for flat hunting in Berlin as the first review cards.
    for v in B1_WOHNUNGSSUCHE_LESSON.vocabulary[:3]:
        db.add(
            Flashcard(
                user_id=user.id,
                study_plan_id=study_plan.id,
                word=f"{v['gender']} {v['word']}" if not v["word"].startswith(v["gender"]) else v["word"],
                definition=v["translation"],
                translation=v["translation"],
                example_sentence=v["example"],
                ease_factor=2.5,
                interval=0,
                repetitions=0,
                next_review=date.today(),
            )
        )
    await db.commit()
    return user


async def get_teacher_config(db: AsyncSession, user_id: int) -> MiraTeacherConfig | None:
    return await db.scalar(select(MiraTeacherConfig).where(MiraTeacherConfig.user_id == user_id))


async def get_or_create_teacher_config(db: AsyncSession, user_id: int) -> MiraTeacherConfig:
    """Mira's settings for the learner; a missing row is created with the defaults."""
    cfg = await get_teacher_config(db, user_id)
    if cfg is None:
        cfg = MiraTeacherConfig(user_id=user_id)
        db.add(cfg)
        await db.commit()  # durable like the learner; column defaults are applied now
    return cfg
