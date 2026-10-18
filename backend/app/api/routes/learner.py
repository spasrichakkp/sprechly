"""Learner profile, Mira's teaching settings and the learning context."""

from fastapi import APIRouter

from app.api.deps import CurrentLearner, DbSession, TeacherConfig
from app.schemas.learner import (
    LearnerProfileResponse,
    LearnerProfileUpdate,
    MiraLearningContextResponse,
    TeacherConfigResponse,
    TeacherConfigUpdate,
)
from app.services.learner.context import build_learner_context
from app.services.learner.profile import (
    apply_profile_update,
    apply_teacher_config_update,
    profile_response,
    teacher_config_response,
)

router = APIRouter(prefix="/api/mira", tags=["mira"])


@router.get("/profile", response_model=LearnerProfileResponse)
async def get_learner_profile(learner: CurrentLearner, cfg: TeacherConfig) -> LearnerProfileResponse:
    return profile_response(learner, cfg)


@router.post("/profile", response_model=LearnerProfileResponse)
async def update_learner_profile(
    data: LearnerProfileUpdate, db: DbSession, learner: CurrentLearner, cfg: TeacherConfig
) -> LearnerProfileResponse:
    apply_profile_update(learner, cfg, data)
    await db.commit()
    return profile_response(learner, cfg)


@router.get("/character", response_model=TeacherConfigResponse)
async def get_teacher_config(cfg: TeacherConfig) -> TeacherConfigResponse:
    return teacher_config_response(cfg)


@router.post("/character", response_model=TeacherConfigResponse)
async def update_teacher_config(
    data: TeacherConfigUpdate, db: DbSession, cfg: TeacherConfig
) -> TeacherConfigResponse:
    apply_teacher_config_update(cfg, data)
    await db.commit()
    return teacher_config_response(cfg)


@router.get("/learning-context", response_model=MiraLearningContextResponse)
async def get_mira_learning_context(db: DbSession, learner: CurrentLearner) -> MiraLearningContextResponse:
    context = await build_learner_context(db, learner.id)
    return MiraLearningContextResponse(
        level=str(context["level"]),
        level_note="Vorläufiges Übungsniveau aus deinem Profil; keine offizielle CEFR-Bescheinigung.",
        message_count=int(context["message_count"]),
        focus_areas=list(context["focus_areas"]),
        next_step=str(context["next_step"]),
    )
