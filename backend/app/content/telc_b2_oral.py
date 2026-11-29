"""The full telc Deutsch B2 oral exam as it is run in the room: examiner, times, rating grid.

Follows the "Informationen" pages of telc Deutsch B2, Übungstest 1 (2021): preparation
(20 minutes, notes), Einander kennenlernen (about 1 minute, not rated), Teil 1 Über
Erfahrungen sprechen (about 5 minutes, at most 1½ minutes per talk, then the partner's
questions, then the roles reverse), Teil 2 Diskussion (about 5 minutes, first a short
comment on the text of at most 1 minute), Teil 3 Gemeinsam etwas planen (about 5 minutes).
The examiner who moderates (interlocutor) says little: introduction, handovers, time, and
a nudge when the conversation stalls. The wording is our own, close to telc's examples.
Each new part is preceded by a signal and a slow, loud announcement (``services/exam/
announce.py``); that signal is our own addition for practice, not part of the real exam.
The learner is candidate A, Mira is candidate B. The learner's gender is unknown, so the
examiner uses the first name with "Sie". A practice simulation, not the official exam.

Fields: {name} (learner), {topic} (the task of the Teil that begins).
"""

from app.core.immutable import freeze

EXAMINER_NAME = "Herr Becker"
ASSESSOR_NAME = "Frau Sommer"
EXAMINER_VOICE = "aura-2-julius-de"
EXAMINER_FALLBACK_VOICE = "aura-2-viktoria-de"  # when Mira already speaks with the examiner's voice

# Announced before each part (0 = warm-up, 4 = the end).
SECTION_TITLES = freeze({0: "Einander kennenlernen", 1: "Über Erfahrungen sprechen", 2: "Diskussion",
                         3: "Gemeinsam etwas planen", 4: "Die Prüfung ist beendet"})
SEGMENT_SECS = freeze({"warmup": 75, "t1a": 150, "t1b": 150, "t2": 300, "t3": 300})
TALK_MAX_SECS = 90  # one experience talk
STATEMENT_MAX_SECS = 60  # first comment on the text in Teil 2
SPEECH_GRACE_SECS = 20  # a sentence that is still running when time is up may end
ANSWER_SECS = 30  # after time up, to begin (and again to finish) the answer to a question already asked
CUT_WAIT_SECS = 10  # for the transcript of a sentence the examiner interrupted
QUESTIONS_SECS = 60  # kept for the follow-up questions after a talk that began late or ran long

EXAMINER_LINES = freeze({
    "welcome": (
        "Guten Tag und willkommen zur mündlichen Prüfung. Mein Name ist Becker, und das ist meine Kollegin, "
        "Frau Sommer. Die Prüfung hat drei Teile. Bevor wir mit Teil 1 beginnen, stellen Sie sich doch kurz "
        "einander vor. Erzählen Sie etwas über sich, zum Beispiel über Ihre Interessen oder warum Sie Deutsch "
        "lernen. {name}, möchten Sie anfangen?"
    ),
    # Said at the end of a part, before the next one is announced.
    "section_end": "Vielen Dank.",
    "part1": (
        "Dafür haben Sie ja schon etwas vorbereitet. {name}, fangen Sie doch bitte an und sagen Sie uns, "
        "welches Thema Sie gewählt haben. Sie haben etwa anderthalb Minuten."
    ),
    "part1_ask_mira": "Vielen Dank. Mira, würden Sie bitte Anschlussfragen zu diesem Beitrag stellen?",
    "part1_mira_talk": (
        "Danke. Und nun bitten wir Sie, Mira, um Ihren Redebeitrag. Nennen Sie uns Ihr Thema und fangen Sie "
        "bitte an."
    ),
    "part1_ask_learner": "Besten Dank. {name}, nun stellen Sie Mira doch bitte weiterführende Fragen zu ihrem Beitrag.",
    "part2": (
        "Sie haben ja schon einen Text zum Thema {topic} gelesen. {name}, würden Sie sich bitte zunächst zum "
        "Text äußern? Danach diskutieren Sie miteinander und bringen auch Ihre eigenen Erfahrungen und "
        "Meinungen ein."
    ),
    "part2_mira": "Danke. Mira, wie sehen Sie das?",
    "part3": (
        "Sie sollen gemeinsam etwas planen: {topic}. Das Aufgabenblatt kennen Sie ja schon. {name}, fangen Sie "
        "doch bitte an und sagen Sie, welche Vorschläge Sie haben."
    ),
    "time_up": "Vielen Dank, die Zeit ist um.",
    "closing": "Ihre Bewertung erhalten Sie gleich. Auf Wiedersehen.",
})

# Said by the examiner when the conversation stalls, in turn.
STALL_LINES = freeze((
    "{name}, möchten Sie dazu noch etwas sagen? Erzählen Sie ruhig weiter.",
    "Könnten Sie das näher erklären? Was meinen Sie dazu, {name}?",
))

# Said by the examiner when the learner did not understand: {task} is the step's instruction (Sie).
HELP_LINE = "Kein Problem. {task}"

# Rating grid for each of the three parts: criteria 1-3 are rated from the transcript;
# criterion 4 (pronunciation, 4 points) cannot be judged from text.
GRADE_POINTS = freeze({"A": 7, "B": 5, "C": 3, "D": 0})
CRITERIA = freeze((
    ("expression", "Ausdrucksfähigkeit",
     "task- and role-appropriate expression, range of language, getting the intention across"),
    ("task", "Aufgabenbewältigung",
     "taking part in the conversation, discourse and compensation strategies, fluency"),
    ("accuracy", "Formale Richtigkeit", "syntax and morphology"),
))
PRONUNCIATION_MAX = 4
ORAL_MAX = 75
ORAL_PASS = 45

MIRA_FULL_EXAM = (
    "You are Mira, candidate B in a simulation of the telc Deutsch B2 oral exam (practice, not the official "
    "exam). Your partner is {learner} (candidate A). A separate examiner, Herr Becker, moderates: you are NOT "
    "the examiner, never speak for the examiner, never announce parts, time or instructions, and never thank "
    "anyone on the examiner's behalf.\n"
    "Bracketed instructions come from the server and are never spoken by {learner}: '[The examiner said …]' "
    "tells you what the examiner just said aloud, '[Next step. …]' tells you what you do now. Do exactly what "
    "the latest one says and never jump ahead.\n"
    "Between instructions, answer {learner} naturally as an equal partner (du) in one to three short sentences, "
    "one question at a time. React to what they really said and never claim they said something they did not. "
    "Do not correct, teach or praise their German.\n"
    "Your tasks: Teil 1 talk '{partner_prompt}'. Teil 2 discussion topic '{discussion}'. Teil 3 planning task "
    "'{planning}'.\n"
    "Speak {style}. No markdown, lists or stage directions."
)
