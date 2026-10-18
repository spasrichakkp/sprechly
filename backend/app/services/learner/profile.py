"""The learner's profile and Mira's teaching settings: responses and validated updates."""

from app.content.languages import NATIVE_LANGUAGES
from app.content.scenarios import EXAM_SCENARIO_FOR_LEVEL
from app.core.clock import utc_now
from app.core.errors import InvalidInputError
from app.core.serialization import dump_json, load_json
from app.models.mira import MiraTeacherConfig
from app.models.user import User
from app.schemas.learner import (
    LanguageOption,
    LearnerProfileResponse,
    LearnerProfileUpdate,
    TeacherConfigResponse,
    TeacherConfigUpdate,
)
from app.services.exam.levels import normalize_exam_level
from app.services.learner.identity import (
    explanation_language_codes,
    learner_identity,
    native_language,
    normalize_display_name,
)

# The Settings dropdown of every supported native language, sorted once.
NATIVE_LANGUAGE_OPTIONS: tuple[LanguageOption, ...] = tuple(
    LanguageOption(code=language.code, label=f"{language.name_de} · {language.endonym}")
    for language in sorted(NATIVE_LANGUAGES.values(), key=lambda item: item.name_de)
)
_FALLBACK_GOALS = ["berlin_daily_life", "flat_hunting"]


def explanation_label(code: str) -> str:
    if code == "en":
        return "English (standard)"
    if code == "de":
        return "Deutsch (volle Immersion)"
    language = native_language(code)
    return f"{language.name_de} · {language.endonym} (Muttersprache)"


def profile_response(user: User, cfg: MiraTeacherConfig) -> LearnerProfileResponse:
    identity = learner_identity(user)
    explanation_codes = explanation_language_codes(identity.language.code)
    explanation_language = cfg.explanation_language
    if explanation_language not in explanation_codes:
        explanation_language = "en"
    goals = load_json(user.learning_goals, _FALLBACK_GOALS) if user.learning_goals else []
    return LearnerProfileResponse(
        id=user.id,
        name=user.username,
        display_name=identity.name,
        native_language=identity.language.code,
        native_language_name=identity.language.name_de,
        target_language=user.target_language,
        explanation_language=explanation_language,
        current_level=cfg.cefr_level,
        bio=user.bio or "",
        learning_goals=goals,
        native_language_options=list(NATIVE_LANGUAGE_OPTIONS),
        explanation_language_options=[
            LanguageOption(code=code, label=explanation_label(code)) for code in explanation_codes
        ],
    )


def apply_profile_update(user: User, cfg: MiraTeacherConfig, data: LearnerProfileUpdate) -> None:
    """Validate and apply a Settings save; raises ``InvalidInputError`` and changes nothing then."""
    display_name = None
    if data.display_name is not None:
        try:
            display_name = normalize_display_name(data.display_name)
        except ValueError as err:
            raise InvalidInputError(str(err)) from err
    if data.native_language is not None and data.native_language not in NATIVE_LANGUAGES:
        raise InvalidInputError("Diese Muttersprache wird nicht unterstützt.")
    new_native = data.native_language or user.native_language
    if (
        data.explanation_language is not None
        and data.explanation_language not in explanation_language_codes(new_native)
    ):
        raise InvalidInputError("Erklärungen gibt es auf Englisch, Deutsch oder in deiner Muttersprache.")

    if display_name is not None:
        user.display_name = display_name
    if data.native_language is not None:
        previous = user.native_language
        user.native_language = data.native_language
        # Explanations "in my native language" follow the new native language.
        if previous != data.native_language and cfg.explanation_language == previous:
            cfg.explanation_language = data.native_language
    if data.explanation_language is not None:
        cfg.explanation_language = data.explanation_language
    if data.bio is not None:
        user.bio = data.bio
    if data.learning_goals is not None:
        user.learning_goals = dump_json(data.learning_goals)
    if data.current_level is not None:
        cfg.cefr_level = data.current_level


def teacher_config_response(cfg: MiraTeacherConfig) -> TeacherConfigResponse:
    return TeacherConfigResponse(
        name=cfg.name,
        tone=cfg.tone,
        correction_mode=cfg.correction_mode,
        speaking_speed=cfg.speaking_speed,
        explanation_language=cfg.explanation_language,
        target_language=cfg.target_language,
        cefr_level=cfg.cefr_level,
        avatar_model=cfg.avatar_model,
        active_scenario_id=cfg.active_scenario_id,
        exam_level=normalize_exam_level(cfg.exam_level),
    )


def apply_teacher_config_update(cfg: MiraTeacherConfig, data: TeacherConfigUpdate) -> None:
    for field in ("tone", "correction_mode", "speaking_speed", "explanation_language", "cefr_level", "active_scenario_id"):
        value = getattr(data, field)
        if value is not None:
            setattr(cfg, field, value)
    if data.exam_level is not None:
        cfg.exam_level = data.exam_level
        # An exam scenario of the other level moves to the matching task of this one.
        current = cfg.active_scenario_id or ""
        cfg.active_scenario_id = EXAM_SCENARIO_FOR_LEVEL[data.exam_level].get(current, current)
    cfg.updated_at = utc_now()
