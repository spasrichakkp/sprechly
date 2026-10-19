"""Schriftlicher Ausdruck: rate the learner's letter or e-mail with the telc criteria I–III.

The model grades each criterion A–D (instructions in ``writing_prompt.py``) and quotes
the learner's own words for every correction; the points are computed here
(``scoring.writing_points``), never taken from the model. Criterion I is counted from
the Leitpunkte the model marked as treated (at B2 with the learner's own aspect), an
off-topic text gets D everywhere, and B1 bonus points count only where telc allows them.
Without a key or with a provider error the text is kept and the report says it was not
rated (0 of 45 is not counted as a result).
"""

import re

from pydantic import ValidationError

from app.content.telc_written import WRITING_CRITERION_IDS, WRITING_DESCRIPTORS, WRITING_MAX_SCORE
from app.core.config import settings
from app.models.mira import ExamLevel
from app.schemas.mock_exam import (
    WritingCriterionGrade,
    WritingEvaluationReply,
    WritingReport,
    WritingTask,
)
from app.services.learner.api_keys import MISSING_KEY_MESSAGE
from app.services.llm.openrouter import parse_json_object
from app.services.mock_exam.calls import MockExamError, complete, log_event
from app.services.mock_exam.checks import word_count
from app.services.mock_exam.scoring import bonus_allowed, leitpunkte_grade, writing_points
from app.services.mock_exam.writing_prompt import evaluation_prompt

__all__ = ["evaluate_letter", "evaluation_prompt"]

ATTEMPTS = 2
TOO_SHORT_WORDS = 20
NOT_RATED = "Dein Text ist gespeichert, konnte aber gerade nicht bewertet werden."


def _folded(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def _problem(reply: WritingEvaluationReply, task: WritingTask) -> str | None:
    if {c.criterion for c in reply.criteria} != set(WRITING_CRITERION_IDS):
        return "criteria must contain each of the three criteria exactly once"
    if len(reply.leitpunkte_covered) != len(task.leitpunkte):
        return f"leitpunkte_covered must have exactly {len(task.leitpunkte)} values"
    return None


def _criteria(reply: WritingEvaluationReply, level: ExamLevel) -> list[WritingCriterionGrade]:
    """The model's grades in telc order, criterion I counted from the Leitpunkte it marked.

    An off-topic text gets D in every criterion (telc: "Thema verfehlt").
    """
    order = {criterion: i for i, criterion in enumerate(WRITING_CRITERION_IDS)}
    criteria = sorted(reply.criteria, key=lambda c: order[c.criterion])
    if reply.off_topic:
        return [c.model_copy(update={"grade": "D"}) for c in criteria]
    counted = leitpunkte_grade(reply.leitpunkte_covered, level, reply.own_aspect)
    if criteria[0].grade != counted:
        # The model's grade contradicts its own Leitpunkte (seen: all four covered, graded B).
        log_event("mock_exam_writing_leitpunkte_regraded", level=level.value, model=criteria[0].grade, counted=counted)
    return [criteria[0].model_copy(update={"grade": counted}), *criteria[1:]]


def _report(reply: WritingEvaluationReply, text: str, level: ExamLevel) -> WritingReport:
    folded = _folded(text)
    quoted = [c for c in reply.corrections if _folded(c.original) in folded]
    if len(quoted) < len(reply.corrections):
        log_event("mock_exam_writing_unquoted_corrections", dropped=len(reply.corrections) - len(quoted))
    titles = {criterion: d["title"] for criterion, d in WRITING_DESCRIPTORS[level].items()}
    criteria = _criteria(reply, level)
    bonus = bonus_allowed(criteria, level)  # stored only when it counted
    return WritingReport(
        assessed=True,
        score=writing_points(
            criteria, level, bonus_variety=reply.bonus_variety, bonus_scope=reply.bonus_scope
        ),
        max_score=WRITING_MAX_SCORE,
        criteria=[{**c.model_dump(), "title": titles[c.criterion]} for c in criteria],
        leitpunkte_covered=reply.leitpunkte_covered,
        own_aspect=level is ExamLevel.B2 and reply.own_aspect and not reply.off_topic,
        off_topic=reply.off_topic,
        bonus_variety=bonus and reply.bonus_variety,
        bonus_scope=bonus and reply.bonus_scope,
        corrections=quoted,
        summary=reply.summary,
        improved_version=reply.improved_version,
        word_count=word_count(text),
    )


async def evaluate_letter(
    level: ExamLevel, task: WritingTask, text: str, explanation_language: str, api_key: str | None
) -> WritingReport:
    words = word_count(text)
    if words < TOO_SHORT_WORDS:
        return WritingReport(
            assessed=True, score=0.0, word_count=words,
            leitpunkte_covered=[False] * len(task.leitpunkte),
            message="Der Text ist zu kurz für eine Bewertung (0 Punkte).",
        )
    if not api_key:
        return WritingReport(assessed=False, word_count=words, message=MISSING_KEY_MESSAGE)
    messages = [
        {"role": "system", "content": evaluation_prompt(level, task, explanation_language)},
        {"role": "user", "content": f"The learner's letter:\n\n{text}"},
    ]
    for attempt in range(1, ATTEMPTS + 1):
        try:
            content = await complete(messages, api_key, model=settings.MIRA_MOCK_EXAM_MODEL, max_tokens=3000)
        except MockExamError as err:
            return WritingReport(assessed=False, word_count=words, message=err.detail if err.account else NOT_RATED)
        try:
            reply = WritingEvaluationReply.model_validate(parse_json_object(content) or {})
            problem = _problem(reply, task)
        except ValidationError as err:
            problem = str(err).splitlines()[0][:300]
        if problem is None:
            return _report(reply, text, level)
        log_event("mock_exam_writing_schema_mismatch", attempt=attempt, problem=problem[:200])
        messages = [
            *messages[:2],
            {"role": "assistant", "content": content[:8000]},
            {"role": "user", "content": f"That JSON was rejected: {problem}. Return the corrected JSON."},
        ]
    return WritingReport(assessed=False, word_count=words, message=NOT_RATED)
