"""Mira's typed-turn reply and its parts (corrections, hints, board notes)."""

from pydantic import BaseModel, Field

from app.schemas.common import TAFEL_SESSION_ID_PATTERN


class BoardAction(BaseModel):
    action: str = "create_sticky"  # "create_sticky", "create_sentence_bracket", "highlight_item", "clear"
    item_id: str | None = None
    x: float = 120.0
    y: float = 150.0
    color: str = "#fef08a"
    title: str | None = None
    text: str = ""
    bracket_data: dict[str, str] | None = None


class CorrectionItem(BaseModel):
    original: str
    corrected: str
    reason: str
    category: str  # "case", "gender", "word_order", "vocabulary", "preposition", "register"
    retry_question: str


class HintLadder(BaseModel):
    step: int = Field(ge=1, le=3)
    type: str  # "grammar_clue", "structural_frame", "worked_example"
    text: str


class MiraTurnResponse(BaseModel):
    german_text: str
    english_translation: str
    explanation_text: str | None = None
    explanation_language: str = "en"
    avatar_mood: str = "neutral"  # "neutral", "happy", "thoughtful"
    avatar_state: str = "speaking"  # "speaking", "listening", "thinking", "idle"
    corrections: list[CorrectionItem] = []
    hint: HintLadder | None = None
    board_actions: list[BoardAction] = []
    next_action: str | None = None
    completed: bool = False
    conversation_id: int | None = None


class TurnRequest(BaseModel):
    user_text: str = Field(min_length=1, max_length=8000)
    mode: str = "conversation"  # "conversation", "guided_practice", "exam_simulation"
    conversation_id: int | None = None
    scenario: str | None = None
    explanation_language: str | None = None
    history: list[dict[str, str]] = Field(default_factory=list)
    # Optional model for typed replies (Settings); the key is the account's own (never sent here).
    openrouter_model: str | None = None
    # True when the browser also sent this text to /tafel/check, which then owns the
    # notebook entry; saving this turn's own corrections too would list a mistake twice.
    tafel_checked: bool = False
    # The page's Tafel session; Mira's board notes from this turn belong to it.
    tafel_session_id: str | None = Field(default=None, pattern=TAFEL_SESSION_ID_PATTERN)
