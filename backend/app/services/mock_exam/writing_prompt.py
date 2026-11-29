"""The rater's instructions for the Schriftlicher Ausdruck, per level.

Both levels: the criteria with their A–D descriptors (``WRITING_DESCRIPTORS``), which
Leitpunkte count as treated, corrections that keep the learner's meaning and an
improved version that is a model text. B1: a letter with a date line, all four
Leitpunkte, bonus points, no length. B2: a semi-formal e-mail with a Betreff, three
Leitpunkte or two and an own aspect, at least 150 words, no bonus.
"""

from app.content.telc_written import GENERATION, WRITING_CRITERION_IDS, WRITING_DESCRIPTORS
from app.models.mira import ExamLevel
from app.models.mock_exam import MockSection
from app.schemas.mock_exam import WritingTask
from app.services.learner.identity import language_name


def _criteria_text(level: ExamLevel) -> str:
    lines = []
    for criterion in WRITING_CRITERION_IDS:
        d = WRITING_DESCRIPTORS[level][criterion]
        grades = "; ".join(f"{grade} = {d[grade]}" for grade in "ABCD")
        lines.append(f"- {criterion} ({d['title']}): {d['covers']}. {grades}.")
    return "\n".join(lines)


def _task_text(level: ExamLevel, task: WritingTask) -> str:
    leitpunkte = "\n".join(f"{i}. {point}" for i, point in enumerate(task.leitpunkte, start=1))
    return (
        f"You are a certified telc Deutsch {level.value} rater marking the Schriftlicher Ausdruck of a mock exam. "
        "Rate fairly by the telc criteria at this level; this is practice, not an official result.\n"
        f"Task ({task.formality}): {task.title}\nSituation: {task.situation}\nAuftrag: {task.task}\n"
        f"Leitpunkte:\n{leitpunkte}\n"
    )


_B1_RULES = (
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
)

_B2_RULES = (
    "- The learner must treat three of the four Leitpunkte, or two and one further aspect of their own choice "
    "that fits the situation. leitpunkte_covered: true only when that Leitpunkt is treated adequately in "
    "content at B2 level (more than one single complex sentence; a mere mention is false). own_aspect: true "
    "only when the e-mail treats a further aspect of its own that fits the situation just as adequately. "
    "Grade criterion I by the count of true values plus the own aspect, as described above. If the e-mail "
    "takes up the topic but misses the situation (e.g. an application instead of a request for information), "
    "mark no Leitpunkt as covered.\n"
    "- off_topic: true only when the text has nothing or hardly anything to do with the task; then grade every "
    "criterion D.\n"
    "- Criterion II: name in its comment a missing Betreff, Anrede or closing formula, a wrong or wavering "
    "register, and Leitpunkte listed without logical links. Sender, recipient and date are not required in "
    "this e-mail. Both 'Sehr geehrte Frau …' and 'Liebe Frau …' can suit a semi-formal e-mail; judge the "
    "register as a whole.\n"
    "- Criterion III: compare with the descriptors above; a D here does not change the other criteria.\n"
)


def _shared_rules(level: ExamLevel) -> str:
    """Corrections and the improved version: the learner's meaning stays, the model text is idiomatic."""
    if level is ExamLevel.B1:
        model = ("a model letter at B1 built from the learner's letter", "start with a date line; keep a suitable "
                 "Anrede and Gruß; treat every Leitpunkt adequately")
    else:
        model = ("a model e-mail at B2 built from the learner's e-mail", "start with a Betreff line; keep a "
                 "suitable Anrede and closing formula; treat the Leitpunkte the learner chose (at least three, or "
                 "two and their own aspect) adequately")
    return (
        "- corrections: up to 8 of the most important errors; original = the learner's exact words copied from "
        "the text, corrected = those words corrected with the SAME meaning (if the learner wrote 'wegen meinem "
        "Studium muss ich Geld sparen', never turn it into spending less on the studies).\n"
        f"- improved_version: {model[0]}. Fix every error; use idiomatic standard German a native speaker would "
        "write (no stiff or literal phrases such as 'Danach frage ich zur Bezahlung' or 'Ich bitte Sie "
        f"vielmals'); keep the learner's meaning and ideas; {model[1]}, adding only what that needs (turn a mere "
        "mention into the question or information the Leitpunkt asks for).\n"
    )


def _reply_shape(level: ExamLevel, leitpunkte: int) -> str:
    extra = (' "bonus_variety": bool, "bonus_scope": bool,' if level is ExamLevel.B1
             else ' "own_aspect": bool, "off_topic": bool,')
    return (
        'Return JSON only: {"criteria": [{"criterion": "leitpunkte"|"kommunikative_gestaltung"|'
        '"formale_richtigkeit", "grade": "A"|"B"|"C"|"D", "comment": str} × 3], '
        f'"leitpunkte_covered": [bool × {leitpunkte}],{extra} '
        '"corrections": [{"original": str, "corrected": str, "explanation": str}], "summary": str, '
        '"improved_version": str}'
    )


def evaluation_prompt(level: ExamLevel, task: WritingTask, explanation_language: str) -> str:
    notes = "simple German" if explanation_language == "de" else language_name(explanation_language)
    min_words = GENERATION[level][MockSection.SCHREIBEN]["min_words"]
    length = f"Expected length: at least {min_words} words.\n" if min_words else ""  # telc B1 sets none
    return (
        _task_text(level, task)
        + length
        + f"Criteria, each graded A–D:\n{_criteria_text(level)}\n"
        + "Rules:\n"
        + (_B1_RULES if level is ExamLevel.B1 else _B2_RULES)
        + _shared_rules(level)
        + f"comment, explanation and summary in {notes}.\n"
        + _reply_shape(level, len(task.leitpunkte))
    )
