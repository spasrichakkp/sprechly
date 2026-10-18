"""Turning the model's JSON reply into Mira's turn (with safe defaults and checked reasons)."""

import json
import re
from typing import Any

from app.schemas.tutor import BoardAction, CorrectionItem, MiraTurnResponse
from app.services.tutor.corrections import consistent_reason


def lenient_json(raw: str) -> dict[str, Any] | None:
    """Safely parse LLM JSON responses, handling code fences or minor syntax errors."""
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    try:
        return json.loads(text)
    except Exception:
        pass

    # Regex fallback for LLM key-value extraction
    g_match = re.search(r'"german_text"\s*:\s*"((?:[^"\\]|\\.)*)"', text)
    e_match = re.search(r'"english_translation"\s*:\s*"((?:[^"\\]|\\.)*)"', text)
    m_match = re.search(r'"avatar_mood"\s*:\s*"([^"]+)"', text)

    if g_match:
        return {
            "german_text": g_match.group(1).replace(r'\"', '"'),
            "english_translation": e_match.group(1).replace(r'\"', '"') if e_match else "",
            "explanation_text": None,
            "avatar_mood": m_match.group(1) if m_match else "happy",
            "corrections": [],
            "board_actions": []
        }
    return None


def _corrections(parsed: dict[str, Any], mode: str, rule_corrections: list[CorrectionItem]) -> list[CorrectionItem]:
    corrections = [
        CorrectionItem(
            original=c.get("original", ""),
            corrected=c.get("corrected", ""),
            reason=consistent_reason(
                str(c.get("original", "")), str(c.get("corrected", "")), str(c.get("reason", ""))
            ),
            category=c.get("category", "grammar"),
            retry_question=c.get("retry_question", ""),
        )
        for c in parsed.get("corrections", [])
        if isinstance(c, dict) and "original" in c and "corrected" in c
    ]
    if corrections or not rule_corrections:
        return corrections
    # The model found nothing: fall back to the rule checks, as the mode allows.
    if mode == "conversation":
        return rule_corrections[:2]
    if mode == "guided_practice":
        return rule_corrections
    return []


def _board_actions(parsed: dict[str, Any]) -> list[BoardAction]:
    return [
        BoardAction(
            action=ba.get("action", "create_sticky"),
            title=ba.get("title"),
            text=ba.get("text", ""),
            color=ba.get("color", "#fef08a"),
            bracket_data=ba.get("bracket_data"),
        )
        for ba in parsed.get("board_actions", [])
        if isinstance(ba, dict) and "action" in ba
    ]


def turn_from_model(
    parsed: dict[str, Any], mode: str, rule_corrections: list[CorrectionItem], explanation_language: str
) -> MiraTurnResponse:
    return MiraTurnResponse(
        german_text=parsed.get("german_text", ""),
        english_translation=parsed.get("english_translation", ""),
        explanation_text=parsed.get("explanation_text"),
        explanation_language=parsed.get("explanation_language", explanation_language),
        avatar_mood=parsed.get("avatar_mood", "happy"),
        avatar_state="speaking",
        corrections=_corrections(parsed, mode, rule_corrections),
        board_actions=_board_actions(parsed),
        next_action="Antworte auf Deutsch oder stelle eine Rückfrage an Mira.",
    )
