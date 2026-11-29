"""What B1 and B2 mean for Mira: speaking style, conversation goal, rubric, skills, scoring.

Texts that go into prompts; the evaluation and the live prompts read them by level.
"""

from collections.abc import Mapping

from app.core.immutable import freeze
from app.models.mira import ExamLevel

# Speaking style Mira uses in a live exam practice at each level.
SPEAKING_STYLE = freeze({
    ExamLevel.B1: "warm, calm, clear B1 Hochdeutsch",
    ExamLevel.B2: "natural, fluent B2 Hochdeutsch with varied connectors and precise vocabulary",
})


# How Mira pitches Einfach Reden (live and typed) for the learner's training goal.
CONVERSATION_GOAL = freeze({
    ExamLevel.B1: (
        "Training goal: B1 (telc-oriented). Speak clear B1 German: everyday vocabulary, short "
        "main clauses with common connectors (weil, dass, wenn)."
    ),
    ExamLevel.B2: (
        "Training goal: B2 (telc-oriented). Speak natural B2 German and invite B2 language: "
        "giving reasons and counter-arguments, hypotheses with Konjunktiv II, Passiv, "
        "relative clauses, two-part connectors (zwar … aber, je … desto, sowohl … als auch) "
        "and precise, less everyday vocabulary. Ask questions that need an opinion with "
        "reasons, not a one-word answer."
    ),
})


# Evaluation: what each practice criterion looks for at the level.
RUBRIC_DESCRIPTORS = freeze({
    ExamLevel.B1: {
        "vocabulary": "B1 range, appropriate register, idiomatic expressions.",
        "task": "Addressed all task points, clear argumentation, relevant ideas.",
        "accuracy": "Correct V2 sentence order, Nebensatz verb-end position, case endings (Akk/Dat), verb conjugations.",
        "interaction": "Active turn-taking, answering partner's questions, suggesting compromise, asking mutual questions.",
    },
    ExamLevel.B2: {
        "vocabulary": (
            "B2 range: precise and varied vocabulary, Nomen-Verb-Verbindungen, abstract topics, "
            "few repetitions, register suited to a presentation or discussion."
        ),
        "task": (
            "Eurasia telc B2 format. Teil 1: a coherent talk of about two minutes on the topic "
            "(introduction, the cue points, conclusion), relevant answers to the examiner's questions "
            "and an accurate explanation of one aspect of the partner's presentation. Teil 2: keeps a "
            "natural small talk going from the input (reacts, tells about themselves, asks back). "
            "Teil 3: makes suggestions, reacts to the partner's suggestions and reaches a shared plan."
        ),
        "accuracy": (
            "B2 structures used correctly: V2 and verb-final order, case and adjective endings, "
            "Konjunktiv II, Passiv, relative clauses, infinitive clauses, two-part connectors."
        ),
        "interaction": (
            "Reacts to the partner and the examiner, asks and answers follow-up questions, agrees or "
            "disagrees politely with reasons, uses the right register (Sie to the examiner, du "
            "among fellow students) and works towards a shared plan."
        ),
    },
})


# Evaluation, B2 in the standard telc oral format ("telc allgemein"): replaces the "task" text above
# for those topics. Each Teil is worth a third of the oral exam; at least 60 % are needed.
TELC_B2_TASK_DESCRIPTOR = (
    "Standard telc B2 oral format. Teil 1: a coherent talk of about 1.5-2 minutes on a concrete experience "
    "(what happened, why it mattered, an evaluation), natural answers to the partner's follow-up questions and, "
    "after the roles reverse, 1-2 relevant follow-up questions of their own. Teil 2: sums up the core issue of the "
    "stimulus text, takes a clear position with arguments and examples, reacts directly to the partner's points "
    "(agrees with limits, politely disagrees, asks counter-questions) and reaches a nuanced conclusion. Teil 3: "
    "negotiates the points of the planning task with suggestions, alternatives and compromises, takes turns and "
    "agrees who does what. Do not score pronunciation or intonation: it cannot be judged from a transcript."
)


# Evaluation: the grammar, vocabulary and discourse skills the level expects. The
# evaluator reports for each one whether the learner used it correctly, used it with
# errors or did not show it, quoting the learner's own words (see LevelSkillCheck).
LEVEL_SKILLS: Mapping[ExamLevel, tuple[Mapping[str, str], ...]] = freeze({
    ExamLevel.B1: [
        {"skill": "Haupt- und Nebensatz (V2, Verb am Ende)", "area": "grammar",
         "look_for": "V2 in main clauses; verb-final after weil, dass, wenn, ob, als"},
        {"skill": "Perfekt und Präteritum", "area": "grammar",
         "look_for": "haben/sein + Partizip II; war, hatte, Modalverben im Präteritum"},
        {"skill": "Kasus nach Verben und Präpositionen", "area": "grammar",
         "look_for": "Akkusativ/Dativ objects, Wechselpräpositionen, articles and endings"},
        {"skill": "Modalverben und trennbare Verben", "area": "grammar",
         "look_for": "Satzklammer with können/müssen/wollen and separable verbs"},
        {"skill": "Höfliche Bitten und Vorschläge (würde, könnte, hätte gern)", "area": "grammar",
         "look_for": "Konjunktiv II forms used for requests and suggestions"},
        {"skill": "Alltags- und Berufswortschatz", "area": "vocabulary",
         "look_for": "everyday and work words with article; topic-appropriate nouns and verbs"},
        {"skill": "Redemittel für Meinung, Vorschlag und Zustimmung", "area": "vocabulary",
         "look_for": "Meiner Meinung nach, Ich finde, dass, Wie wäre es, Da hast du recht"},
        {"skill": "Begründen und Beispiele geben", "area": "discourse",
         "look_for": "a reason (weil, denn, deshalb) or an example for an opinion"},
    ],
    ExamLevel.B2: [
        {"skill": "Konjunktiv II (Hypothese, Wunsch, Ratschlag)", "area": "grammar",
         "look_for": "wäre, hätte, würde + Infinitiv, könnte; Konjunktiv II der Vergangenheit (hätte … gemacht)"},
        {"skill": "Passiv (auch mit Modalverb)", "area": "grammar",
         "look_for": "wird gemacht, wurde gebaut, muss geklärt werden, ist eröffnet worden"},
        {"skill": "Relativsätze (auch mit Präposition)", "area": "grammar",
         "look_for": "der/die/das, dem, deren, mit dem, für die; correct case and verb-final"},
        {"skill": "Zweiteilige Konnektoren", "area": "grammar",
         "look_for": "zwar … aber, sowohl … als auch, weder … noch, je … desto, entweder … oder, nicht nur … sondern auch"},
        {"skill": "Nebensätze und Infinitivsätze für Argumente", "area": "grammar",
         "look_for": "obwohl, während, falls, sodass, indem; um/ohne/statt … zu"},
        {"skill": "Genitiv und Präpositionen mit Genitiv", "area": "grammar",
         "look_for": "wegen, trotz, während, aufgrund + Genitiv; des/der endings"},
        {"skill": "Präziser, abstrakter Wortschatz und Nomen-Verb-Verbindungen", "area": "vocabulary",
         "look_for": "eine Entscheidung treffen, in Frage kommen, Kritik üben; precise instead of general words"},
        {"skill": "Redemittel zum Argumentieren und Abwägen", "area": "vocabulary",
         "look_for": "Einerseits … andererseits, Ich bin der Ansicht, Dagegen spricht, Unter der Bedingung, dass"},
        {"skill": "Strukturierte Argumentation", "area": "discourse",
         "look_for": "claim, reason, example, counter-argument, conclusion; reacts to the partner's arguments"},
    ],
})


# Evaluation: how strictly to score at the level. B2 needs B2 language, not only
# error-free B1 sentences; the score must say how close the learner is to B2.
SCORING_CALIBRATION = freeze({
    ExamLevel.B1: (
        "Score against B1 expectations. Simple but correct sentences that complete the task "
        "are good B1. Do not demand B2 structures; reward clear reasons, questions and "
        "complete sentences."
    ),
    ExamLevel.B2: (
        "Score strictly against B2 expectations, not B1. Error-free but simple B1 sentences "
        "(short main clauses, only weil/dass/und, everyday words) earn at most 6/10 per line and "
        "at most 9/15 for Ausdrucksfähigkeit & Wortschatz and for Formale Richtigkeit. More than "
        "10/15 for Formale Richtigkeit needs at least two different B2 structures from the "
        "checklist used correctly; more than 10/15 for Ausdrucksfähigkeit needs several precise, "
        "less everyday words or Nomen-Verb-Verbindungen. Repeated errors in B1 basics (V2, "
        "verb-final, case endings) cap Formale Richtigkeit at 7/15. Aufgabenbewältigung above "
        "10/15 needs a structured presentation or argument with reasons, examples and a "
        "counter-argument. In improved_example, show a natural B2 version (for example with a "
        "connector, Konjunktiv II or Passiv) when the learner's sentence is only B1."
    ),
})
