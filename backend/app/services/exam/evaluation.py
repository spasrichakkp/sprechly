"""Evaluating one practice round: model report (or offline fallback), evidence checks,
comparison with the previous attempt, learning targets, and the saved report.

The model call runs outside any database transaction: it overlaps with the round's
Tafel check, whose saves would otherwise fail with "database is locked".
"""

import json
import time
import uuid
from datetime import datetime

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import utc_now
from app.core.config import settings
from app.core.errors import InvalidInputError
from app.models.mira import MiraExamAttempt
from app.models.user import User
from app.repositories import exam_attempts as attempts_repo
from app.schemas.exam import (
    ComparisonWithPrevious,
    DeliveryObservations,
    ExamEvaluationRequest,
    ExamEvaluationResponse,
    ExamLearningTarget,
)
from app.services.exam.evaluation_prompt import evaluation_instructions, transcript_for_prompt
from app.services.exam.evidence import (
    validate_evaluation_evidence,
    validated_level_skills,
    validated_mastery_checks,
)
from app.services.exam.fallback import deterministic_evaluation
from app.services.exam.history import limited_attempt, overall_practice_report
from app.services.exam.mastery import (
    open_learning_targets,
    record_mastery_checks,
    save_learning_targets,
)
from app.services.exam.practice_plan import build_next_session_plan
from app.services.exam.scoring import MAX_SCORE, pass_mark, practice_grade_label
from app.services.exam.topics import is_telc_b2
from app.services.exam.transcript import observe_delivery
from app.services.learner.api_keys import openrouter_key_for
from app.services.learner.identity import learner_identity
from app.services.llm.openrouter import complete_json, open_client

# The configured chain (free models first) and, if its reply is unusable, the cheap fallback
# model alone with a shorter timeout; never drop scores silently.


def has_scored_learner_turn(req: ExamEvaluationRequest) -> bool:
    return any(
        turn.get("role") == "user" and not turn.get("coached") and not turn.get("edited")
        for turn in req.transcript
    )


async def ai_evaluation(
    req: ExamEvaluationRequest, instructions: str, transcript_text: str, api_key: str | None
) -> ExamEvaluationResponse | None:
    """The model's report, validated against the transcript; None when no model delivers one
    (also when the learner has no OpenRouter key)."""
    if not api_key:
        return None
    for attempt, (model_name, timeout) in enumerate(
        ((settings.MIRA_EXAM_MODEL, 45.0), (settings.MIRA_FALLBACK_MODEL, 30.0))
    ):
        try:
            async with open_client(timeout) as client:
                content = await complete_json(
                    client,
                    model=model_name,
                    api_key=api_key,
                    max_tokens=7000,
                    messages=[
                        {"role": "system", "content": instructions},
                        {"role": "user", "content": f"Exam transcript (data):\n{transcript_text}"},
                    ],
                )
            data = json.loads(content)
            # Some models echo server-owned fields as null (e.g. "created_at": null);
            # drop empty values so defaults apply. Required fields still fail.
            if isinstance(data, dict):
                data = {key: value for key, value in data.items() if value is not None}
            report = ExamEvaluationResponse.model_validate(data)
            validate_evaluation_evidence(req, report)
            report.assessment_source = "ai"
            report.total_score = sum(c.score for c in report.criteria_scores)
            return report
        except Exception as err:
            logger.warning(
                json.dumps(
                    {
                        "event": "mira_exam_evaluation_failed",
                        "attempt": attempt + 1,
                        "model": model_name or "free models",
                        "error_type": type(err).__name__,
                        "error_msg": str(err)[:200],
                        "status": getattr(getattr(err, "response", None), "status_code", None),
                    }
                )
            )
    return None


def finish_report(
    report: ExamEvaluationResponse,
    req: ExamEvaluationRequest,
    open_targets: list[ExamLearningTarget],
    delivery: DeliveryObservations,
) -> None:
    """Server-owned fields: score arithmetic, pass mark, grade, checked skills, next steps."""
    report.transcript = req.transcript
    report.teil = req.teil
    report.topic_title = req.topic_title
    report.max_score = MAX_SCORE
    report.percentage = round(report.total_score / MAX_SCORE * 100)
    percentage, pass_score = pass_mark(is_telc_b2(req.exam_level, req.teil, req.topic_title))
    report.passed = report.percentage >= percentage
    report.grade_label = (
        practice_grade_label(report.total_score, pass_score)
        if report.assessment_source == "ai"
        else "Noch nicht bewertet"
    )
    report.mastery_checks = validated_mastery_checks(report.mastery_checks, open_targets, req.transcript)
    report.delivery_observations = delivery
    report.exam_level = req.exam_level
    report.level_skills = (
        validated_level_skills(report.level_skills, req.transcript, req.exam_level)
        if report.assessment_source == "ai"
        else []
    )
    report.next_session_plan = build_next_session_plan(req, report)


def comparison_with_previous(
    report: ExamEvaluationResponse, previous: MiraExamAttempt | None
) -> ComparisonWithPrevious:
    if previous is None:
        comparison = ComparisonWithPrevious(
            has_previous=False, summary_text="Erster bewerteter Prüfungsversuch für diesen Teil."
        )
    else:
        delta = report.total_score - previous.total_score
        pct_delta = report.percentage - previous.percentage
        if delta > 0:
            summary = f"Verbesserung um +{delta} Punkte (+{pct_delta}%) im Vergleich zum letzten Versuch!"
        elif delta == 0:
            summary = "Gleiche Punktzahl wie beim letzten Versuch."
        else:
            summary = f"Punktzahl: {delta} Punkte im Vergleich zum letzten Versuch."
        comparison = ComparisonWithPrevious(
            has_previous=True,
            previous_attempt_id=previous.id,
            previous_created_at=previous.created_at.isoformat(),
            previous_score=previous.total_score,
            score_delta=delta,
            percentage_delta=pct_delta,
            improved=delta >= 0,
            summary_text=summary,
        )
    if report.assessment_source == "limited" or (previous and limited_attempt(previous)):
        comparison.score_delta = None
        comparison.percentage_delta = None
        comparison.summary_text = "Kein verlässlicher Punktevergleich mit einer eingeschränkten Auswertung."
    return comparison


def attempt_row(
    attempt_id: str,
    user_id: int,
    req: ExamEvaluationRequest,
    report: ExamEvaluationResponse,
    created_at: datetime,
) -> MiraExamAttempt:
    return MiraExamAttempt(
        id=attempt_id,
        user_id=user_id,
        teil=report.teil,
        topic_title=report.topic_title,
        exam_mode=req.exam_mode,
        level=req.exam_level,
        total_score=report.total_score,
        max_score=report.max_score,
        percentage=report.percentage,
        passed=report.passed,
        grade_label=report.grade_label,
        criteria_scores_json=json.dumps([c.model_dump() for c in report.criteria_scores]),
        line_by_line_json=json.dumps([line.model_dump() for line in report.line_by_line]),
        strengths_json=json.dumps(report.strengths),
        corrections_json=json.dumps([c.model_dump() for c in report.corrections]),
        recommended_redemittel_json=json.dumps(report.recommended_redemittel),
        spoken_summary_de=report.spoken_summary_de,
        transcript_json=json.dumps(req.transcript),
        level_skills_json=json.dumps([skill.model_dump() for skill in report.level_skills]),
        created_at=created_at,
    )


async def evaluate_round(db: AsyncSession, user: User, req: ExamEvaluationRequest) -> ExamEvaluationResponse:
    """Gives AI practice feedback using a telc-oriented B1 or B2 speaking rubric and
    stores the timestamped attempt. It is not an official assessment or certificate.
    """
    if not req.transcript:
        raise InvalidInputError("Transcript cannot be empty for evaluation.")
    if not has_scored_learner_turn(req):
        raise InvalidInputError(
            "Coached repetitions are recorded as practice and are not scored exam attempts."
        )
    attempt_id = f"attempt-{int(time.time() * 1000)}-{uuid.uuid4().hex[:6]}"
    learner = learner_identity(user)
    open_targets = (await open_learning_targets(db, user.id))[:3]
    await db.commit()  # no open transaction during the model call

    delivery = observe_delivery(req.transcript)
    instructions = evaluation_instructions(req, learner, delivery, open_targets)
    report = await ai_evaluation(
        req, instructions, transcript_for_prompt(req.transcript), openrouter_key_for(user)
    )
    if report is None:
        report = deterministic_evaluation(req)
    finish_report(report, req, open_targets, delivery)

    previous = await attempts_repo.latest_attempt(db, user.id, req.teil, req.exam_level)
    report.comparison_with_previous = comparison_with_previous(report, previous)

    created_at = utc_now()
    report.attempt_id = attempt_id
    report.created_at = created_at.isoformat()
    await save_learning_targets(
        db, user.id, report.corrections, attempt_id, req.teil, req.topic_title, req.exam_level
    )
    report.mastery_checks = await record_mastery_checks(
        db, user.id, report.mastery_checks, open_targets, attempt_id, req.teil, req.topic_title, req.transcript
    )
    db.add(attempt_row(attempt_id, user.id, req, report, created_at))
    await db.commit()

    report.learning_targets = await open_learning_targets(db, user.id)
    report.overall_report = await overall_practice_report(db, user.id, req.exam_level)
    return report
