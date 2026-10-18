"""Learning targets from exam rounds and their transcript-backed mastery progress.

B1 and B2 share targets (they are the learner's own mistakes). A pattern counts as
mastered only after independent correct uses across tasks and sessions.
"""

import re
import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.models.mira import ExamLevel, MiraLearningEvidenceKind, MiraMistake, MiraMistakeEvidence
from app.repositories import learning_targets as targets_repo
from app.schemas.exam import CorrectionWorkedExample, ExamLearningTarget, MasteryTargetCheck
from app.services.exam.evidence import validated_mastery_checks
from app.services.exam.levels import exam_target_prefix, strip_exam_target_prefix
from app.services.exam.transcript import normalized_evidence_text

_NON_WORD = re.compile(r"\W+")


def mastery_progress(target: MiraMistake, events: list[MiraMistakeEvidence]) -> dict[str, Any]:
    source_topic = next(
        (
            event.topic_title.casefold()
            for event in events
            if event.kind == MiraLearningEvidenceKind.TARGET_OPENED
        ),
        "",
    )
    correct_events: list[MiraMistakeEvidence] = []
    current_streak_events: list[MiraMistakeEvidence] = []
    coached_sessions = 0
    consecutive_correct = 0
    has_returned_error = False
    for event in sorted(events, key=lambda item: (item.created_at, item.id)):
        if event.kind == MiraLearningEvidenceKind.COACHED_REPEAT:
            coached_sessions += 1
        elif event.kind == MiraLearningEvidenceKind.CORRECT_USE:
            correct_events.append(event)
            current_streak_events.append(event)
            consecutive_correct += 1
            has_returned_error = False
        elif event.kind == MiraLearningEvidenceKind.ERROR_RETURNED:
            consecutive_correct = 0
            current_streak_events = []
            has_returned_error = True

    topics = list(
        dict.fromkeys(
            event.topic_title.strip()
            for event in current_streak_events
            if event.topic_title.strip()
        )
    )
    has_transfer = (
        any(topic.casefold() != source_topic for topic in topics)
        if source_topic
        else len(topics) >= 2
    )
    attempt_count = len({event.attempt_id for event in current_streak_events})
    if target.mastered:
        stage = "mastered"
    elif consecutive_correct >= 3 and attempt_count >= 3 and len(topics) >= 2 and has_transfer:
        stage = "mastered"
    elif consecutive_correct >= 2 and has_transfer:
        stage = "stable"
    elif has_returned_error:
        stage = "unstable"
    elif correct_events:
        stage = "unstable"
    elif coached_sessions:
        stage = "learning"
    else:
        stage = "new"

    next_step = {
        "new": "Übe das Muster einmal mit Mira; diese Wiederholung zählt noch nicht als sicher.",
        "learning": "Bilde in einer späteren Aufgabe einen eigenen Satz ohne Satzrahmen.",
        "unstable": "Der letzte Fehler setzt die Serie zurück. Verwende das Muster in einem neuen eigenen Satz.",
        "stable": "Ein weiterer spontaner richtiger Satz in einer späteren Aufgabe bestätigt die Übertragung.",
        "mastered": "In mehreren Aufgaben und Themen spontan richtig verwendet.",
    }[stage]
    return {
        "mastery_stage": stage,
        "correct_uses": len(correct_events),
        "consecutive_correct": consecutive_correct,
        "transfer_topics": topics,
        "coached_sessions": coached_sessions,
        "next_step": next_step,
    }


def target_response(target: MiraMistake, events: Sequence[MiraMistakeEvidence]) -> ExamLearningTarget:
    return ExamLearningTarget(
        id=target.id,
        original_text=target.original_text,
        corrected_text=target.corrected_text,
        category=strip_exam_target_prefix(target.category),
        reason=target.reason_english,
        created_at=target.created_at.isoformat(),
        **mastery_progress(target, list(events)),
    )


async def open_learning_targets(db: AsyncSession, user_id: int) -> list[ExamLearningTarget]:
    targets = await targets_repo.open_targets(db, user_id)
    if not targets:
        return []
    evidence = await targets_repo.evidence_by_target(db, (target.id for target in targets))
    return [target_response(row, evidence[row.id]) for row in targets]


async def learning_target_response(db: AsyncSession, target: MiraMistake) -> ExamLearningTarget:
    return target_response(target, await targets_repo.evidence_of(db, target.id))


def _category_key(category: str) -> str:
    return strip_exam_target_prefix(category).casefold()


def _target_key(category: str, corrected_text: str) -> tuple[str, str]:
    return _category_key(category), _NON_WORD.sub(" ", corrected_text).strip().casefold()


def _reason_key(category: str, reason: str) -> tuple[str, str]:
    return _category_key(category), normalized_evidence_text(reason)


async def save_learning_targets(
    db: AsyncSession,
    user_id: int,
    corrections: list[CorrectionWorkedExample],
    attempt_id: str,
    teil: int,
    topic_title: str,
    level: ExamLevel = ExamLevel.B1,
) -> None:
    """Create correction targets and reopen mastered patterns when an error returns.

    B1 and B2 share targets: a mistake found at either level reopens the same entry.
    An existing target matches by its corrected sentence, or else by an identical
    explanation in the same category (when exactly one target has it).
    """
    existing_rows = await targets_repo.all_targets(db, user_id)
    by_target: dict[tuple[str, str], MiraMistake] = {}
    by_reason: dict[tuple[str, str], list[MiraMistake]] = {}

    def index(row: MiraMistake) -> None:
        by_target[_target_key(row.category, row.corrected_text)] = row
        by_reason.setdefault(_reason_key(row.category, row.reason_english), []).append(row)

    for row in existing_rows:
        index(row)
    new_target_ids: set[int] = set()
    recorded_errors: set[int] = set()
    for correction in corrections:
        category = f"{exam_target_prefix(level)} {correction.error_category}"[:50]
        if not correction.corrected_example.strip():
            continue
        current = by_target.get(_target_key(category, correction.corrected_example))
        if current is None:
            similar = by_reason.get(_reason_key(category, correction.explanation), [])
            if len(similar) == 1:
                current = similar[0]
        if current:
            current.mastered = False
            if current.id in new_target_ids or current.id in recorded_errors:
                continue
            db.add(
                MiraMistakeEvidence(
                    target_id=current.id,
                    attempt_id=attempt_id,
                    kind=MiraLearningEvidenceKind.ERROR_RETURNED,
                    teil=teil,
                    topic_title=topic_title,
                    evidence_quote=correction.original_text[:500],
                )
            )
            recorded_errors.add(current.id)
            continue

        target = MiraMistake(
            user_id=user_id,
            original_text=correction.original_text,
            corrected_text=correction.corrected_example,
            category=category,
            reason_english=correction.explanation,
            retry_prompt=f"Sprich die Zielformulierung frei nach: {correction.corrected_example}",
            mastered=False,
        )
        db.add(target)
        await db.flush()
        db.add(
            MiraMistakeEvidence(
                target_id=target.id,
                attempt_id=attempt_id,
                kind=MiraLearningEvidenceKind.TARGET_OPENED,
                teil=teil,
                topic_title=topic_title,
                evidence_quote=correction.original_text[:500],
            )
        )
        index(target)
        new_target_ids.add(target.id)


async def record_mastery_checks(
    db: AsyncSession,
    user_id: int,
    checks: list[MasteryTargetCheck],
    open_targets: list[ExamLearningTarget],
    attempt_id: str,
    teil: int,
    topic_title: str,
    transcript: list[dict[str, Any]],
) -> list[MasteryTargetCheck]:
    accepted = validated_mastery_checks(checks, open_targets, transcript)
    for check in accepted:
        target = await targets_repo.get_open_target(db, user_id, check.target_id)
        if target is None or await targets_repo.has_evidence(db, target.id, attempt_id):
            continue
        db.add(
            MiraMistakeEvidence(
                target_id=target.id,
                attempt_id=attempt_id,
                kind=(
                    MiraLearningEvidenceKind.CORRECT_USE
                    if check.outcome == "correct"
                    else MiraLearningEvidenceKind.ERROR_RETURNED
                ),
                teil=teil,
                topic_title=topic_title,
                turn_index=check.turn_index,
                evidence_quote=check.evidence_quote,
            )
        )
        if check.outcome == "error":
            continue
        await db.flush()
        history = await targets_repo.evidence_of(db, target.id)
        if mastery_progress(target, list(history))["mastery_stage"] == "mastered":
            target.mastered = True
    return accepted


async def require_target(db: AsyncSession, user_id: int, target_id: int) -> MiraMistake:
    target = await targets_repo.get_target(db, user_id, target_id)
    if target is None:
        raise NotFoundError("Lernziel nicht gefunden.")
    return target


def reopen_target(target: MiraMistake, mastered: bool) -> None:
    """The learner may reopen a target; only Mira marks one mastered, from evidence."""
    if mastered:
        raise ConflictError(
            "Mira bestätigt ein Lernziel erst nach mehreren freien, richtigen Anwendungen."
        )
    target.mastered = False


def add_coached_practice(
    db: AsyncSession, target: MiraMistake, teil: int, topic_title: str, learner_turns: list[str]
) -> bool:
    """Record a guided repetition as practice, never as proof of independent mastery."""
    turns = [turn.strip()[:350] for turn in learner_turns if turn.strip()]
    if not turns:
        return False
    db.add(
        MiraMistakeEvidence(
            target_id=target.id,
            attempt_id=f"coach-{uuid.uuid4().hex}",
            kind=MiraLearningEvidenceKind.COACHED_REPEAT,
            teil=teil,
            topic_title=topic_title,
            evidence_quote="\n".join(turns[:8])[:2000],
        )
    )
    return True
