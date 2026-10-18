"""Checks that a model's evaluation is backed by the learner's own words.

Every claim (line verdicts, corrections, level skills, mastery checks) must quote an
unedited, uncoached learner turn; unsupported claims are dropped or rejected.
"""

import re
from typing import Any

from app.content.levels import LEVEL_SKILLS
from app.models.mira import ExamLevel
from app.schemas.exam import (
    ExamEvaluationRequest,
    ExamEvaluationResponse,
    ExamLearningTarget,
    LevelSkillCheck,
    MasteryTargetCheck,
)
from app.services.exam.transcript import normalized_evidence_text, quote_text


def validated_level_skills(
    checks: list[LevelSkillCheck], transcript: list[dict[str, Any]], level: ExamLevel
) -> list[LevelSkillCheck]:
    """One entry per checklist skill; a claimed use must quote the learner's own words.

    Skills the model did not report, or reported with a quote that is not in an
    unedited, uncoached learner turn, are listed as not shown.
    """
    learner_turns = {
        int(turn.get("turn_index", index + 1)): quote_text(str(turn.get("content", "")))
        for index, turn in enumerate(transcript)
        if turn.get("role") == "user" and not turn.get("edited") and not turn.get("coached")
    }
    specs = {spec["skill"].casefold(): spec for spec in LEVEL_SKILLS[level]}
    accepted: dict[str, LevelSkillCheck] = {}
    for check in checks:
        spec = specs.get(check.skill.strip().casefold())
        if spec is None or spec["skill"] in accepted:
            continue
        check.skill = spec["skill"]
        check.area = spec["area"]  # type: ignore[assignment]
        check.note = check.note.strip()[:300]
        if check.status == "not_shown":
            check.evidence_quote = None
            check.turn_index = None
        else:
            quote = quote_text(check.evidence_quote or "")
            turns = [index for index, text in learner_turns.items() if quote and quote in text]
            if not turns:
                continue
            if check.turn_index not in turns:
                check.turn_index = turns[0]
            check.evidence_quote = (check.evidence_quote or "").strip()[:240]
        accepted[spec["skill"]] = check
    return [
        accepted.get(spec["skill"])
        or LevelSkillCheck(
            skill=spec["skill"],
            area=spec["area"],  # type: ignore[arg-type]
            status="not_shown",
            note="In dieser Runde nicht gezeigt.",
        )
        for spec in LEVEL_SKILLS[level]
    ]


def validated_mastery_checks(
    checks: list[MasteryTargetCheck],
    open_targets: list[ExamLearningTarget],
    transcript: list[dict[str, Any]],
) -> list[MasteryTargetCheck]:
    """Accept only checks tied to an exact, unedited learner transcript quote."""
    target_by_id = {target.id: target for target in open_targets}
    turn_by_index: dict[int, dict[str, Any]] = {}
    for index, turn in enumerate(transcript):
        try:
            turn_index = int(turn.get("turn_index", index + 1))
        except (TypeError, ValueError):
            continue
        turn_by_index[turn_index] = turn
    accepted: list[MasteryTargetCheck] = []
    seen_targets: set[int] = set()
    for check in checks[:3]:
        target = target_by_id.get(check.target_id)
        turn = turn_by_index.get(check.turn_index)
        if (
            target is None
            or turn is None
            or check.target_id in seen_targets
            or turn.get("role") != "user"
            or turn.get("edited")
            or turn.get("coached")
        ):
            continue
        quote = normalized_evidence_text(check.evidence_quote)
        learner_text = normalized_evidence_text(str(turn.get("content", "")))
        if not quote or quote not in learner_text:
            continue

        # Reject direct copying when the immediately preceding teacher turn gave
        # the saved answer back to the learner in this same attempt.
        target_words = set(normalized_evidence_text(target.corrected_text).split())
        recent_teacher_turns = [
            turn_by_index.get(index)
            for index in range(max(1, check.turn_index - 3), check.turn_index)
        ]
        was_shown_target = any(
            previous_turn
            and previous_turn.get("role") in {"teacher", "assistant"}
            and len(
                target_words
                & set(normalized_evidence_text(str(previous_turn.get("content", ""))).split())
            )
            / max(1, len(target_words))
            >= 0.7
            for previous_turn in recent_teacher_turns
        )
        if was_shown_target:
            continue
        accepted.append(check)
        seen_targets.add(check.target_id)
    return accepted


def validate_evaluation_evidence(
    req: ExamEvaluationRequest, report: ExamEvaluationResponse
) -> None:
    expected = {
        int(t.get("turn_index", i + 1)): t["content"].strip()
        for i, t in enumerate(req.transcript)
        if t.get("role") == "user"
        and not t.get("edited")
        and not t.get("coached")
    }
    if len(report.criteria_scores) != 5 or {line.turn_index for line in report.line_by_line} != set(expected):
        raise ValueError("Incomplete assessment coverage")
    if len(report.line_by_line) != len(expected):
        raise ValueError("Duplicate learner lines")
    for line in report.line_by_line:
        exp_text = expected[line.turn_index]
        actual_clean = re.sub(r"[^\w\s]", "", line.spoken_text.strip()).lower()
        exp_clean = re.sub(r"[^\w\s]", "", exp_text).lower()
        if actual_clean != exp_clean:
            raise ValueError("Assessment changed the recognized learner text")
        line.spoken_text = exp_text
        if line.verdict == "unassessed" or (line.improved_example or "").strip():
            continue
        if line.verdict in ("correct", "acceptable_variation"):
            # A sound sentence is its own model; models often leave this out, and one
            # missing optional example must not throw the whole report away.
            line.improved_example = exp_text
            continue
        # An error needs a worked fix: the line's own, or the matching correction's.
        fix = next(
            (c.corrected_example for c in report.corrections
             if c.corrected_example.strip() and c.original_text.strip() and c.original_text.strip().lower() in exp_text.lower()),
            None,
        )
        if fix is None:
            raise ValueError("Missing worked sentence")
        line.improved_example = fix
        if line.verdict == "unassessed":
            line.assessed = False
    for correction in report.corrections:
        corr_clean = re.sub(r"[^\w\s]", "", correction.original_text.strip()).lower()
        if not any(
            corr_clean in re.sub(r"[^\w\s]", "", text).lower()
            for text in expected.values()
        ):
            raise ValueError("Correction lacks learner evidence")
