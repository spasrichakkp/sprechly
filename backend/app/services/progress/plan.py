"""Today's plan: the mistake area to practise, the mistake map and the exam part to train next.

The focus area is the one Mira corrected most in the last two weeks (then the one with the
most open mistakes); its practice items are its newest open mistakes, as review cards so the
browser builds the same practice tasks. The exam part is one never practised at the training
level (a different one each day), otherwise the one with the weakest last two results.
"""

from collections import defaultdict
from collections.abc import Sequence
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.content.telc_written import SECTION_ORDER, SECTIONS, section_max_score
from app.models.flashcard import Flashcard
from app.models.mira import ExamLevel, MiraMistake
from app.repositories import exam_attempts as attempts_repo
from app.repositories import mock_exams as mock_repo
from app.schemas.progress import (
    AreaProgress,
    ExamPartProgress,
    ExamResult,
    FocusArea,
    NextExamPart,
    PracticeCard,
)
from app.services.exam.topics import EXAM_TOPICS
from app.services.mock_exam.scoring import section_was_answered
from app.services.progress.activity import Activity
from app.services.progress.areas import AREA_IDS, AREA_LABELS, area_of
from app.services.progress.days import LocalDays
from app.services.tafel.notebook import card_key, mistake_key

FOCUS_PRACTICE_ITEMS = 5
RESULTS_SHOWN = 5
RESULTS_COMPARED = 2


def area_progress(mistakes: Sequence[MiraMistake], activity: Activity) -> list[AreaProgress]:
    """Open and mastered mistakes per area, and how often each was corrected this and last week."""
    open_count: dict[str, int] = defaultdict(int)
    mastered: dict[str, int] = defaultdict(int)
    for mistake in mistakes:
        (mastered if mistake.mastered else open_count)[area_of(mistake.category)] += 1
    return [
        AreaProgress(
            id=area, label=AREA_LABELS[area], open=open_count[area], mastered=mastered[area],
            this_week=activity.corrections[(area, "this")], last_week=activity.corrections[(area, "last")],
        )
        for area in AREA_IDS
        if open_count[area] or mastered[area] or activity.corrections[(area, "this")] or activity.corrections[(area, "last")]
    ]


def focus_area(areas: list[AreaProgress], mistakes: Sequence[MiraMistake], tafel_cards: Sequence[Flashcard]) -> FocusArea | None:
    candidates = [area for area in areas if area.open]
    if not candidates:
        return None
    # "Sonstiges" only when nothing else is open: it has no common rule to practise.
    named = [area for area in candidates if area.id != "sonstiges"] or candidates
    chosen = max(named, key=lambda area: (area.this_week + area.last_week, area.open))
    card_by_key = {card_key(card): card for card in tafel_cards}
    practice: list[PracticeCard] = []
    newest_first = sorted(mistakes, key=lambda m: (m.created_at, m.id), reverse=True)
    for mistake in newest_first:
        if mistake.mastered or area_of(mistake.category) != chosen.id:
            continue
        card = card_by_key.get(mistake_key(mistake))
        practice.append(PracticeCard(
            id=card.id if card else None,
            word=mistake.original_text,
            definition=mistake.corrected_text,
            context=card.translation if card else "",
            example=card.example_sentence if card else mistake.reason_english,
            category=mistake.category,
        ))
        if len(practice) == FOCUS_PRACTICE_ITEMS:
            break
    return FocusArea(
        id=chosen.id, label=chosen.label, open=chosen.open,
        recent=chosen.this_week + chosen.last_week, practice=practice,
    )


def _oral_title(level: ExamLevel, teil: str) -> str:
    part = EXAM_TOPICS[level][teil]
    return str(part.get("short_title") or part.get("title") or f"Teil {teil}")


async def exam_progress(db: AsyncSession, user_id: int, level: ExamLevel, days: LocalDays) -> list[ExamPartProgress]:
    """The last results of every speaking Teil and every Modelltest Teil at the level."""
    oral: dict[str, list[ExamResult]] = defaultdict(list)
    for attempt in await attempts_repo.attempts_at_level(db, user_id, level):
        oral[str(attempt.teil)].append(ExamResult(date=days.date_of(attempt.created_at), ratio=attempt.percentage / 100))
    written: dict[str, list[ExamResult]] = defaultdict(list)
    for section in await mock_repo.scored_sections(db, user_id, level):
        maximum = section_max_score(section.section)
        if maximum and section.score is not None and section.scored_at is not None and section_was_answered(section):
            written[section.section.value].append(
                ExamResult(date=days.date_of(section.scored_at), ratio=round(section.score / maximum, 3))
            )
    parts = [
        ExamPartProgress(kind="oral", key=teil, title=_oral_title(level, teil), results=oral[teil][-RESULTS_SHOWN:])
        for teil in sorted(EXAM_TOPICS[level])
    ]
    parts += [
        ExamPartProgress(kind="written", key=section.value, title=str(SECTIONS[section]["title"]),
                         results=written[section.value][-RESULTS_SHOWN:])
        for section in SECTION_ORDER
    ]
    return parts


def next_exam_part(parts: list[ExamPartProgress], today: date) -> NextExamPart | None:
    if not parts:
        return None
    never = [part for part in parts if not part.results]
    if never:
        chosen = never[today.toordinal() % len(never)]
    else:
        def recent_average(part: ExamPartProgress) -> float:
            last = part.results[-RESULTS_COMPARED:]
            return sum(result.ratio for result in last) / len(last)
        chosen = min(parts, key=recent_average)
    return NextExamPart(
        kind=chosen.kind, key=chosen.key, title=chosen.title,
        last_ratio=chosen.results[-1].ratio if chosen.results else None,
        practised_today=any(result.date == today for result in chosen.results),
    )
