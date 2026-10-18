"""Learner profile, Mira's teaching settings and the learning context."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.mira import ExamLevel


# Schemas
class LanguageOption(BaseModel):
    code: str
    label: str


class LearnerProfileResponse(BaseModel):
    id: int
    name: str
    display_name: str
    native_language: str
    native_language_name: str
    target_language: str
    explanation_language: str
    current_level: str
    bio: str
    learning_goals: list[str]
    # Settings dropdowns: every supported native language, and the explanation
    # languages for the current one (English, the native language, German).
    native_language_options: list[LanguageOption] = Field(default_factory=list)
    explanation_language_options: list[LanguageOption] = Field(default_factory=list)


class LearnerProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=100)
    native_language: str | None = Field(default=None, max_length=10)
    explanation_language: str | None = Field(default=None, max_length=10)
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
    exam_level: ExamLevel = ExamLevel.B1


class TeacherConfigUpdate(BaseModel):
    tone: str | None = None
    correction_mode: str | None = None
    speaking_speed: float | None = None
    explanation_language: str | None = None
    cefr_level: str | None = None
    active_scenario_id: str | None = None
    exam_level: ExamLevel | None = None


class MiraLearningContextResponse(BaseModel):
    level: str
    level_note: str
    message_count: int
    focus_areas: list[str]
    next_step: str
