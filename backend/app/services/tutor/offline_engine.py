"""Mira's offline pedagogical engine: a sound reply when no language model is available.

Grammar questions get a written explanation (Punjabi or English) with two board notes;
everything else gets the scenario's dialogue reply. Corrections found by the rule
checks become board notes, and the correction mode decides how many are shown.
"""

from collections.abc import Mapping
from typing import Any

from app.content.offline_explanations import GRAMMAR_EXPLANATIONS, GRAMMAR_QUESTION_KEYWORDS
from app.schemas.tutor import BoardAction, CorrectionItem, MiraTurnResponse
from app.services.learner.identity import LearnerIdentity
from app.services.tutor.offline_dialogues import DialogueReply, scenario_reply


def is_dativ_question(lower: str) -> bool:
    return "dativ" in lower or "kithon" in lower or "ਕਿੱਥੋਂ" in lower or "ਨੂੰ" in lower


def grammar_reply(lower: str, punjabi: bool, learner: LearnerIdentity) -> tuple[str, DialogueReply]:
    """The written explanation and the spoken reply for a grammar question."""
    topic = "dativ" if is_dativ_question(lower) else "akkusativ"
    explanation = GRAMMAR_EXPLANATIONS[("pa" if punjabi else "en", topic)]
    reply = DialogueReply(
        german_text=explanation.german_text.replace("{name}", learner.name),
        translation=explanation.translation.replace("{name}", learner.name),
        mood="thoughtful",
        board_actions=tuple(BoardAction(**note) for note in explanation.board_notes),
    )
    return explanation.explanation_text, reply


def offline_turn(
    user_text: str,
    mode: str,
    scenario_info: Mapping[str, Any],
    explanation_language: str,
    corrections: list[CorrectionItem],
    learner: LearnerIdentity | None = None,
) -> MiraTurnResponse:
    """Deterministic, authentic German teacher response matching Mira's persona, scenario, and multilingual queries."""
    learner = learner or LearnerIdentity()
    lower = user_text.lower().strip()
    native_query = learner.asks_in_native_language(user_text)
    # The offline engine has written explanations in Punjabi and English only; other
    # explanation languages get the English one (the model writes theirs).
    punjabi = learner.language.code == "pa" and (native_query or explanation_language == "pa")
    reply_language = "pa" if punjabi else "en"

    explanation_text: str | None = None
    if native_query or any(kw in lower for kw in GRAMMAR_QUESTION_KEYWORDS):
        explanation_text, reply = grammar_reply(lower, punjabi, learner)
    else:
        reply = scenario_reply(lower, learner, scenario_info)
    german_text, translation, mood = reply.german_text, reply.translation, reply.mood
    board_actions: list[BoardAction] = list(reply.board_actions)

    # If corrections were found, auto-generate a sticky note for the learner's whiteboard!
    for c in corrections:
        board_actions.append(
            BoardAction(
                action="create_sticky",
                x=150.0 + len(board_actions) * 30,
                y=140.0 + len(board_actions) * 40,
                color="#fecdd3",  # soft pink/coral for correction notes
                title=f"Korrektur: {c.category.title()}",
                text=f"Falsch: {c.original}\nRichtig: {c.corrected}\n\nTipp: {c.reason}"
            )
        )

    # Apply correction mode behavior
    active_corrections: list[CorrectionItem] = []
    if mode == "conversation":
        active_corrections = corrections[:2]
    elif mode == "guided_practice":
        active_corrections = corrections
        if corrections:
            mood = "thoughtful"
    elif mode == "exam_simulation":
        active_corrections = []

    return MiraTurnResponse(
        german_text=german_text,
        english_translation=translation,
        explanation_text=explanation_text,
        explanation_language=reply_language,
        avatar_mood=mood,
        avatar_state="speaking",
        corrections=active_corrections,
        board_actions=board_actions,
        next_action=(
            "Antworte auf Deutsch oder stelle eine Rückfrage an Mira auf Deutsch, Englisch"
            + (f" oder {learner.language.name_de}." if learner.language.code not in {"en", "de"} else ".")
        ),
    )
