"""The training level (B1 or B2) and the category prefix of exam learning targets.

The learner switches the whole app between B1 and B2 training from the header. The
level is stored in ``MiraTeacherConfig.exam_level``; rounds and reports carry the
level they were practised at. Rows saved before B2 existed have no level and are B1.
"""

from app.models.mira import ExamLevel

DEFAULT_EXAM_LEVEL = ExamLevel.B1


def normalize_exam_level(value: str | None) -> ExamLevel:
    """Stored or requested level; anything unknown (including older rows) is B1."""
    try:
        return ExamLevel(str(value or "").upper())
    except ValueError:
        return DEFAULT_EXAM_LEVEL


def exam_target_prefix(level: ExamLevel) -> str:
    """Category prefix of the learning targets saved from exam evaluations."""
    return f"{level.value}-Prüfung:"


# Learning targets are the learner's own mistakes, so B1 and B2 practice share them;
# the prefix only records which level's evaluation found the mistake.
EXAM_TARGET_PREFIXES = tuple(exam_target_prefix(level) for level in ExamLevel)


def strip_exam_target_prefix(category: str) -> str:
    for prefix in EXAM_TARGET_PREFIXES:
        if category.startswith(prefix):
            return category[len(prefix):].strip()
    return category
