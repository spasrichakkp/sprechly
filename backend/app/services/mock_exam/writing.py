"""Schriftlicher Ausdruck: rate the learner's letter with the telc criteria I–III.

The model grades each criterion A–D and quotes the learner's own words for every
correction; the points are computed here (``scoring.writing_points``), never taken
from the model. At B1 criterion I is counted from the Leitpunkte the model marked as
treated, and the bonus points it suggests count only where telc allows them. Without a key or with a provider error the letter is kept and the
report says it was not rated (0 of 45 is not counted as a result).
"""

import re

from pydantic import ValidationError

from app.content.telc_written import (
    GENERATION,
    WRITING_B1_DESCRIPTORS,
    WRITING_CRITERIA,
    WRITING_GRADES,
    WRITING_MAX_SCORE,
)
from app.core.config import settings
from app.models.mira import ExamLevel
from app.models.mock_exam import MockSection
from app.schemas.mock_exam import (
    WritingCriterionGrade,
    WritingEvaluationReply,
    WritingReport,
    WritingTask,
)
from app.services.learner.api_keys import MISSING_KEY_MESSAGE
from app.services.learner.identity import language_name
from app.services.llm.openrouter import parse_json_object
from app.services.mock_exam.calls import MockExamError, complete, log_event
from app.services.mock_exam.checks import word_count
from app.services.mock_exam.scoring import bonus_allowed, leitpunkte_grade, writing_points

ATTEMPTS = 2
TOO_SHORT_WORDS = 20
NOT_RATED = "Dein Text ist gespeichert, konnte aber gerade nicht bewertet werden."


def _criteria_text() -> str:
    return "\n".join(f"- {c['id']} ({c['title']}): {c['look_for']}" for c in WRITING_CRITERIA)


def _b1_criteria_text() -> str:
    lines = []
    for criterion in WRITING_CRITERIA:
        d = WRITING_B1_DESCRIPTORS[criterion["id"]]
        grades = "; ".join(f"{grade} = {d[grade]}" for grade in "ABCD")
        lines.append(f"- {criterion['id']} ({criterion['title']}): {d['covers']}. {grades}.")
    return "\n".join(lines)


def _task_text(level: ExamLevel, task: WritingTask) -> str:
    leitpunkte = "\n".join(f"{i}. {point}" for i, point in enumerate(task.leitpunkte, start=1))
    return (
        f"You are a certified telc Deutsch {level.value} rater marking the Schriftlicher Ausdruck of a mock exam. "
        "Rate fairly by the telc criteria at this level; this is practice, not an official result.\n"
        f"Task ({task.formality}): {task.title}\nSituation: {task.situation}\nAuftrag: {task.task}\n"
        f"Leitpunkte:\n{leitpunkte}\n"
    )


def _b1_prompt(task: WritingTask, notes: str) -> str:
    """telc B1: no length target, criterion I counted from the Leitpunkte, bonus points."""
    return (
        _task_text(ExamLevel.B1, task)
        + f"Criteria, each graded A–D:\n{_b1_criteria_text()}\n"
        "Rules:\n"
        "- leitpunkte_covered: true only when that Leitpunkt is treated adequately in content, not merely "
        "touched. Example: for 'Fragen zum Instrument' the sentence 'Ich habe eine Gitarre gekauft' is not a "
        "question about the instrument, so it is false. Grade criterion I by the count of true values.\n"
        "- Criterion II: name in its comment a missing date line, a missing Anrede or a missing Gruß. In a "
        "halbformell letter both 'Liebe Frau …' and 'Sehr geehrte Frau …' (and 'Herr') are acceptable: do not "
        "mark either down. Judge register by the task's formality.\n"
        "- Criterion III: judge how far the errors impair understanding, as described above.\n"
        "- bonus_variety: true only for clearly above-average variety of vocabulary and structures for B1. "
        "bonus_scope: true only when the content is clearly richer than the Leitpunkte require. Both false when "
        "any criterion is C or D or every criterion is A.\n"
        "- corrections: up to 8 of the most important errors; original = the learner's exact words copied from "
        "the letter, corrected = those words corrected with the SAME meaning (if the learner wrote 'wegen meinem "
        "Studium muss ich Geld sparen', never turn it into spending less on the studies).\n"
        "- improved_version: a model letter at B1 built from the learner's letter. Fix every error; use "
        "idiomatic standard German a native speaker would write (no stiff or literal phrases such as 'Danach "
        "frage ich zur Bezahlung' or 'Ich bitte Sie vielmals'); keep the learner's meaning and ideas; start with "
        "a date line; keep a suitable Anrede and Gruß; treat every Leitpunkt adequately, adding only what that "
        "needs (turn a mere mention into the question or information the Leitpunkt asks for).\n"
        f"comment, explanation and summary in {notes}.\n"
        "Return JSON only: {\"criteria\": [{\"criterion\": \"leitpunkte\"|\"kommunikative_gestaltung\"|"
        "\"formale_richtigkeit\", \"grade\": \"A\"|\"B\"|\"C\"|\"D\", \"comment\": str} × 3], "
        f"\"leitpunkte_covered\": [bool × {len(task.leitpunkte)}], \"bonus_variety\": bool, \"bonus_scope\": bool, "
        "\"corrections\": [{\"original\": str, \"corrected\": str, \"explanation\": str}], \"summary\": str, "
        "\"improved_version\": str}"
    )


def evaluation_prompt(level: ExamLevel, task: WritingTask, explanation_language: str) -> str:
    notes = "simple German" if explanation_language == "de" else language_name(explanation_language)
    if level is ExamLevel.B1:
        return _b1_prompt(task, notes)
    min_words = GENERATION[level][MockSection.SCHREIBEN]["min_words"]
    grades = ", ".join(f"{grade} = {meaning}" for grade, meaning in WRITING_GRADES.items())
    return (
        _task_text(level, task)
        + f"Expected length: at least about {min_words} words.\n"
        f"Criteria, each graded A–D ({grades}):\n{_criteria_text()}\n"
        "Rules: a Leitpunkt counts as covered only with relevant content; missing Anrede/Gruß or the wrong "
        "register lowers criterion II; for III judge how far errors hinder understanding at this level. "
        "corrections: up to 8 of the most important errors; original = the learner's exact words copied "
        "from the letter, corrected = the corrected words. improved_version = the learner's letter "
        "rewritten correctly at the same level, keeping their ideas.\n"
        f"comment, explanation and summary in {notes}.\n"
        "Return JSON only: {\"criteria\": [{\"criterion\": \"leitpunkte\"|\"kommunikative_gestaltung\"|"
        "\"formale_richtigkeit\", \"grade\": \"A\"|\"B\"|\"C\"|\"D\", \"comment\": str} × 3], "
        f"\"leitpunkte_covered\": [bool × {len(task.leitpunkte)}], \"corrections\": [{{\"original\": str, "
        "\"corrected\": str, \"explanation\": str}], \"summary\": str, \"improved_version\": str}"
    )


def _folded(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def _problem(reply: WritingEvaluationReply, task: WritingTask) -> str | None:
    if {c.criterion for c in reply.criteria} != {c["id"] for c in WRITING_CRITERIA}:
        return "criteria must contain each of the three criteria exactly once"
    if len(reply.leitpunkte_covered) != len(task.leitpunkte):
        return f"leitpunkte_covered must have exactly {len(task.leitpunkte)} values"
    return None


def _criteria(reply: WritingEvaluationReply, level: ExamLevel) -> list[WritingCriterionGrade]:
    """The model's grades in telc order; at B1 criterion I is counted from the Leitpunkte it marked."""
    order = {c["id"]: i for i, c in enumerate(WRITING_CRITERIA)}
    criteria = sorted(reply.criteria, key=lambda c: order[c.criterion])
    if level is not ExamLevel.B1:
        return criteria
    counted = leitpunkte_grade(reply.leitpunkte_covered)
    if criteria[0].grade != counted:
        # The model's grade contradicts its own Leitpunkte (seen: all four covered, graded B).
        log_event("mock_exam_writing_leitpunkte_regraded", model=criteria[0].grade, counted=counted)
    return [criteria[0].model_copy(update={"grade": counted}), *criteria[1:]]


def _report(reply: WritingEvaluationReply, text: str, level: ExamLevel) -> WritingReport:
    folded = _folded(text)
    quoted = [c for c in reply.corrections if _folded(c.original) in folded]
    if len(quoted) < len(reply.corrections):
        log_event("mock_exam_writing_unquoted_corrections", dropped=len(reply.corrections) - len(quoted))
    titles = {c["id"]: c["title"] for c in WRITING_CRITERIA}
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
