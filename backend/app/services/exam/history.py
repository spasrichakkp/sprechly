"""Stored exam reports: provenance of old grades, history summaries, overall progress."""

import json
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.serialization import load_json
from app.models.mira import ExamLevel, MiraExamAttempt
from app.repositories import exam_attempts as attempts_repo
from app.repositories.learners import get_teacher_config
from app.schemas.exam import (
    CorrectionWorkedExample,
    ExamAttemptSummary,
    ExamEvaluationResponse,
    ExamLearningTarget,
    LevelSkillCheck,
    LineEvaluation,
    OverallPracticeReport,
    TelcCriteriaScore,
)
from app.services.exam.levels import normalize_exam_level
from app.services.exam.transcript import observe_delivery


async def stored_exam_level(db: AsyncSession, user_id: int) -> ExamLevel:
    cfg = await get_teacher_config(db, user_id)
    return normalize_exam_level(cfg.exam_level if cfg else None)


def limited_attempt(record: MiraExamAttempt) -> bool:
    try:
        criteria = json.loads(record.criteria_scores_json)
    except (TypeError, json.JSONDecodeError):
        return True
    # Old records predate provenance flags, so their numeric grades cannot be
    # vouched for. Preserve the records and offer re-analysis, not a new grade.
    return (
        not criteria
        or any(c.get("assessed") is not True for c in criteria)
        or record.grade_label == "Noch nicht bewertet"
        or "Offline-Fallback" in record.criteria_scores_json
        or "Grobe Textschätzung" in record.criteria_scores_json
    )


async def overall_practice_report(
    db: AsyncSession, user_id: int, level: ExamLevel = ExamLevel.B1
) -> OverallPracticeReport | None:
    records = await attempts_repo.attempts_at_level(db, user_id, level)
    attempts = [attempt for attempt in records if not limited_attempt(attempt)]
    if not attempts:
        return None

    scores_by_criterion: dict[str, list[float]] = {}
    for attempt in attempts:
        for criterion in load_json(attempt.criteria_scores_json, []):
            name = str(criterion.get("criterion", ""))
            if name and isinstance(criterion.get("score"), (int, float)):
                scores_by_criterion.setdefault(name, []).append(float(criterion["score"]))

    weakest = sorted(
        (
            (sum(scores) / len(scores), name)
            for name, scores in scores_by_criterion.items()
            if scores
        ),
        key=lambda entry: entry[0],
    )
    average_score = sum(attempt.total_score for attempt in attempts) / len(attempts)
    average_percentage = round(sum(attempt.percentage for attempt in attempts) / len(attempts))
    if average_percentage >= 70:
        level_label = f"{level.value}-Übungsziel stabil"
    elif average_percentage >= 60:
        level_label = f"Auf dem Weg zum {level.value}-Übungsziel"
    else:
        level_label = "Grundlagen weiter festigen"
    return OverallPracticeReport(
        attempts_count=len(attempts),
        average_score=round(average_score, 1),
        average_percentage=average_percentage,
        level_label=level_label,
        focus_areas=[name for _, name in weakest[:2]],
    )


def attempt_summaries(records: Sequence[MiraExamAttempt]) -> list[ExamAttemptSummary]:
    """History rows, newest first, each with its score change against the attempt before it."""
    limited = [limited_attempt(record) for record in records]  # parsed once per row
    summaries: list[ExamAttemptSummary] = []
    for i, r in enumerate(records):
        delta = None
        previous = records[i + 1] if i + 1 < len(records) else None
        if (
            previous is not None
            and previous.teil == r.teil
            and normalize_exam_level(previous.level) == normalize_exam_level(r.level)
            and not limited[i]
            and not limited[i + 1]
        ):
            delta = r.total_score - previous.total_score
        summaries.append(
            ExamAttemptSummary(
                id=r.id,
                assessment_source="limited" if limited[i] else "ai",
                teil=r.teil,
                topic_title=r.topic_title,
                exam_mode=r.exam_mode,
                total_score=r.total_score,
                max_score=r.max_score,
                percentage=r.percentage,
                passed=r.passed,
                grade_label=r.grade_label,
                turns_count=len(load_json(r.transcript_json, [])),
                created_at=r.created_at.isoformat(),
                score_delta_vs_previous=delta,
                exam_level=normalize_exam_level(r.level),
            )
        )
    return summaries


def report_from_record(
    record: MiraExamAttempt,
    learning_targets: list[ExamLearningTarget],
    overall_report: OverallPracticeReport | None,
) -> ExamEvaluationResponse:
    """A stored report as the evaluation returned it (for Verlauf)."""
    transcript = json.loads(record.transcript_json)
    return ExamEvaluationResponse(
        transcript=transcript,
        attempt_id=record.id,
        assessment_source="limited" if limited_attempt(record) else "ai",
        teil=record.teil,
        topic_title=record.topic_title,
        created_at=record.created_at.isoformat(),
        total_score=record.total_score,
        max_score=record.max_score,
        percentage=record.percentage,
        passed=record.passed,
        grade_label=record.grade_label,
        criteria_scores=[
            TelcCriteriaScore.model_validate(c) for c in json.loads(record.criteria_scores_json)
        ],
        line_by_line=[
            LineEvaluation.model_validate(line) for line in json.loads(record.line_by_line_json)
        ],
        strengths=json.loads(record.strengths_json),
        corrections=[
            CorrectionWorkedExample.model_validate(c) for c in json.loads(record.corrections_json)
        ],
        recommended_redemittel=json.loads(record.recommended_redemittel_json),
        spoken_summary_de=record.spoken_summary_de,
        learning_targets=learning_targets,
        overall_report=overall_report,
        delivery_observations=observe_delivery(transcript),
        exam_level=normalize_exam_level(record.level),
        level_skills=[
            LevelSkillCheck.model_validate(skill) for skill in json.loads(record.level_skills_json or "[]")
        ],
    )
