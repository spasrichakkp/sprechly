"""Live voice calls: provider availability, WebRTC offer, and the start message of a call."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.mira import ExamLevel
from app.schemas.common import TAFEL_SESSION_ID_PATTERN


class LiveOffer(BaseModel):
    sdp: str = Field(min_length=10, max_length=65536)
    scenario: str = Field(default="free_conversation", max_length=100)
    pace: Literal["quick", "balanced", "patient"] = "balanced"


class LiveAvailability(BaseModel):
    configured: bool
    model: str
    message: str
    openai_configured: bool
    gemini_configured: bool = False
    pipecat_configured: bool = False
    livekit_configured: bool = False
    preferred_provider: str = "pipecat"


class LiveHistoryEntry(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=800)

    @field_validator("content")
    @classmethod
    def strip_history_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Conversation history entries cannot be empty.")
        return value


class LiveGuidedTarget(BaseModel):
    id: int = Field(..., gt=0)
    previous_form: str = Field(..., max_length=240)
    target_form: str = Field(..., max_length=240)
    focus: str = Field(..., max_length=120)
    reason: str = Field(default="", max_length=300)


class LiveStart(BaseModel):
    pace: Literal["quick", "balanced", "patient"] = "balanced"
    scenario: str = Field(default="free_conversation", max_length=100)
    sample_rate: Literal[16000, 24000, 44100, 48000] = 24000
    exam_mode: Literal["partner", "teacher", "standard"] = "standard"
    exam_teil: int | None = None
    exam_topic: str | None = None
    guided_target: LiveGuidedTarget | None = None
    who_starts: Literal["mira", "user"] = "mira"
    # B2 Teil 1 stage when the browser reconnects mid-round (services/exam/stages.py).
    exam_stage: Literal["intro", "talk", "talk_over", "questions", "partner", "done"] | None = None
    exam_stage_elapsed: float = Field(default=0.0, ge=0, le=3600)
    # Step of the telc script when the browser reconnects mid-round (services/exam/script.py).
    exam_step: int = Field(default=0, ge=0, le=60)
    # Full B2 exam simulation: the chosen tasks of Teil 1, 2 and 3 (services/exam/full_exam.py).
    exam_full_topics: list[str] | None = Field(default=None, min_length=3, max_length=3)
    resume_session: bool = False
    conversation_history: list[LiveHistoryEntry] = Field(default_factory=list, max_length=24)
    initial_turn_id: int = Field(default=0, ge=0, le=10000)
    conversation_id: int | None = Field(default=None, gt=0)
    teaching_mode: Literal["partner", "teacher"] = "partner"
    tts_voice: Literal[
        "de-DE-SeraphinaMultilingualNeural",
        "de-DE-KatjaNeural",
        "de-DE-AmalaNeural",
        "de-DE-FlorianMultilingualNeural",
        "aura-2-viktoria-de",
        "aura-2-lara-de",
        "aura-2-elara-de",
        "aura-2-aurelia-de",
        "aura-2-julius-de",
    ] = "aura-2-viktoria-de"
    tts_rate: str = Field(default="+0%", pattern=r"^[+-]\d{1,3}%$")
    tts_volume: str = Field(default="+25%", pattern=r"^[+-]\d{1,3}%$")
    tts_pitch: str = Field(default="+0Hz", pattern=r"^[+-]\d{1,3}Hz$")
    # The page's Tafel session; corrections from this call belong to it.
    tafel_session_id: str | None = Field(default=None, pattern=TAFEL_SESSION_ID_PATTERN)
    # B1/B2 training level; defaults to the learner's stored level.
    exam_level: ExamLevel | None = None
    # A brick call (Bausteine tab): chunk ids Mira steers towards without saying them.
    brick_goals: list[str] = Field(default_factory=list, max_length=5)
