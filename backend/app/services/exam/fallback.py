"""Offline report when the model fails: no scores, only safe hints (B1 or B2)."""

import re
from datetime import UTC, datetime
from types import MappingProxyType
from typing import Any

from app.schemas.exam import (
    CorrectionWorkedExample,
    ExamEvaluationRequest,
    ExamEvaluationResponse,
    LineEvaluation,
    TelcCriteriaScore,
)
from app.services.exam.scoring import MAX_SCORE
from app.services.exam.topics import level_redemittel
from app.services.exam.transcript import observe_delivery

CRITERIA = (
    "Ausdruck & Wortschatz",
    "Aufgabenbewältigung & Inhalt",
    "Grammatik & Satzbau",
    "Textzusammenhang & Satzvollständigkeit",
    "Interaktion & Gesprächsführung",
)
NOT_ASSESSED = "Noch nicht bewertet. Die ausführliche Sprachanalyse ist momentan nicht verfügbar."
UNCHECKED_LINE = (
    "Noch nicht sprachlich geprüft. Kontrolliere zuerst, ob die Spracherkennung deinen Satz richtig erfasst hat."
)
# Only a complete, narrowly matched correction is safe without an LLM.
_SEIT_MONATE = re.compile(r"\b(seit\s+(?:zwei|drei|vier|fünf|sechs))\s+Monate\b", flags=re.I)
SEIT_DATIV_NOTE = "Nach 'seit' steht hier der Dativ Plural: seit zwei Monaten."
PRACTICE_FOCUS_BY_TEIL = MappingProxyType(
    {
        1: "Ergänze deine Antworten mit einem Grund oder einem konkreten Beispiel.",
        2: "Verbinde deine Meinung mit einem Grund und einem persönlichen Beispiel.",
        3: "Übe, einen Vorschlag zu machen und gemeinsam einen konkreten Plan festzuhalten.",
    }
)
DEFAULT_PRACTICE_FOCUS = "Erweitere deine Antworten mit einem Grund oder Beispiel."


def _own_turns(transcript: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The learner's own turns: not coached by Mira and not edited afterwards."""
    return [
        turn for turn in transcript if turn.get("role") == "user" and not turn.get("coached") and not turn.get("edited")
    ]


def _line_evaluation(turn: dict[str, Any], number: int) -> tuple[LineEvaluation, CorrectionWorkedExample | None]:
    raw_text = turn.get("content", "").strip()
    improved_text = _SEIT_MONATE.sub(r"\1 Monaten", raw_text)
    correction = None
    if improved_text != raw_text:
        correction = CorrectionWorkedExample(
            original_text=raw_text,
            error_category="seit + Dativ Plural",
            explanation=SEIT_DATIV_NOTE,
            corrected_example=improved_text,
        )
    line = LineEvaluation(
        turn_index=turn.get("turn_index", number),
        spoken_text=raw_text,
        verdict="needs_correction" if correction else "unassessed",
        assessed=False,
        points_awarded=0.0,
        rubric_note=SEIT_DATIV_NOTE if correction else UNCHECKED_LINE,
        improved_example=improved_text if correction else None,
    )
    return line, correction


def _strengths(turns: list[dict[str, Any]]) -> list[str]:
    strengths = []
    if turns:
        strengths.append(f"Du hast dich mit {len(turns)} eigenen Beiträgen am Gespräch beteiligt.")
    if sum(len(turn.get("content", "").split()) for turn in turns) >= 30:
        strengths.append("Du hast genug Inhalt für eine gezielte Rückmeldung zu mehreren Antworten geliefert.")
    return strengths


def _practice_focus(req: ExamEvaluationRequest, corrections: list[CorrectionWorkedExample]) -> str:
    focus = PRACTICE_FOCUS_BY_TEIL.get(req.teil, DEFAULT_PRACTICE_FOCUS)
    if corrections:
        focus = f"Übe als Nächstes besonders: {corrections[0].error_category}."
    delivery = observe_delivery(req.transcript)
    if delivery.filler_count >= 2:
        focus += " Verwende bei einer Denkpause zum Beispiel: 'Lass mich kurz überlegen'."
    if delivery.english_code_switches:
        focus += f" Formuliere die englische Wendung '{delivery.english_code_switches[0]}' noch einmal auf Deutsch."
    return focus


def deterministic_evaluation(req: ExamEvaluationRequest) -> ExamEvaluationResponse:
    """Offline report when the model fails: no scores, only safe hints (B1 or B2)."""
    turns = _own_turns(req.transcript)
    evaluated = [_line_evaluation(turn, number) for number, turn in enumerate(turns, start=1)]
    corrections = [correction for _, correction in evaluated if correction is not None]
    summary_de = (
        f"Das ist eine grobe automatische Text-Rückmeldung, keine verlässliche Sprachbewertung. "
        f"Dein nächster Übungsschritt: {_practice_focus(req, corrections)} "
        "Aussprache und Pausen kann ich aus diesem Transkript nicht beurteilen."
    )
    return ExamEvaluationResponse(
        assessment_source="limited",
        teil=req.teil,
        topic_title=req.topic_title,
        created_at=datetime.now(UTC).isoformat(),
        total_score=0,
        max_score=MAX_SCORE,
        percentage=0,
        passed=False,
        grade_label="Noch nicht bewertet",
        # Offline participation counts are not evidence of language competence.
        criteria_scores=[
            TelcCriteriaScore(criterion=name, score=0, assessed=False, feedback=NOT_ASSESSED) for name in CRITERIA
        ],
        line_by_line=[line for line, _ in evaluated],
        strengths=_strengths(turns),
        corrections=corrections,
        recommended_redemittel=level_redemittel(req.exam_level, req.teil, req.topic_title),
        exam_level=req.exam_level,
        spoken_summary_de=summary_de,
    )
