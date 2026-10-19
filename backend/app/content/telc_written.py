"""The written telc exam (Deutsch B1 / Deutsch B2) as the Modelltest builds and scores it.

One table drives everything: how many items each Teil has, their official numbers,
the answer letters, the points per item, how often a Hören text is played, the time
blocks, the text lengths and themes the generator is given, and the pass mark. The
format follows telc's published Übungstests: Leseverstehen 75, Sprachbausteine 30,
Hörverstehen 75, Schriftlicher Ausdruck 45 = 225 points, passed at 60 % (135).
"""

from collections.abc import Mapping
from typing import Any

from app.core.immutable import freeze
from app.models.mira import ExamLevel
from app.models.mock_exam import MockSection

SECTION_ORDER: tuple[MockSection, ...] = tuple(MockSection)

WRITTEN_MAX_SCORE = 225
WRITTEN_PASS_SCORE = 135  # 60 %
WRITING_MAX_SCORE = 45
WRITING_GRADE_POINTS = freeze({"A": 5, "B": 3, "C": 1, "D": 0})
WRITING_CRITERION_FACTOR = 3  # three criteria × 5 points × 3 = 45
# B1 rating scheme: criterion I follows how many Leitpunkte are treated adequately in content
# (4 → A, 3 → B, 2 → C, at most 1 → D); D in criterion I or III makes the whole letter 0.
WRITING_LEITPUNKTE_GRADES = freeze({4: "A", 3: "B", 2: "C"})
WRITING_ZERO_CRITERIA = ("leitpunkte", "formale_richtigkeit")
# B1 bonus: +1 each for above-average linguistic variety and scope, never with full points or
# with any criterion C or D. telc does not say what happens above 15 raw points; the cap keeps
# the Schriftlicher Ausdruck at its 45 points, so the paper still adds up to 225.
WRITING_BONUS_POINTS = 1
WRITING_RAW_CAP = 15

LETTERS = "abcdefghijklmno"
TRUE_FALSE = ("r", "f")

# Time blocks of the full simulation, in telc order. Lesen and Sprachbausteine share one
# 90-minute block (the order inside it is free); Hören follows the recording.
BLOCKS = freeze([
    {"id": "lesen_sprachbausteine", "title": "Leseverstehen und Sprachbausteine", "minutes": 90,
     "sections": ["lesen_1", "lesen_2", "lesen_3", "sprachbausteine_1", "sprachbausteine_2"]},
    {"id": "hoeren", "title": "Hörverstehen", "minutes": {"B1": 30, "B2": 20},
     "sections": ["hoeren_1", "hoeren_2", "hoeren_3"]},
    {"id": "schreiben", "title": "Schriftlicher Ausdruck", "minutes": 30, "sections": ["schreiben"]},
])

# One entry per Teil. ``first`` is the official number of the first item; ``answers``
# the letters (or r/f) a learner may choose; ``plays`` how often each Hören text runs.
SECTIONS: Mapping[MockSection, Mapping[str, Any]] = freeze({
    MockSection.LESEN_1: {
        "title": "Leseverstehen, Teil 1", "skill": "lesen", "focus": "Globalverstehen",
        "first": 1, "items": 5, "points": 5.0, "answers": LETTERS[:10],
        "instruction": "Lesen Sie die Überschriften a–j und die Texte 1–5. Finden Sie für jeden Text "
                       "die passende Überschrift. Sie können jede Überschrift nur einmal benutzen.",
    },
    MockSection.LESEN_2: {
        "title": "Leseverstehen, Teil 2", "skill": "lesen", "focus": "Detailverstehen",
        "first": 6, "items": 5, "points": 5.0, "answers": "abc",
        "instruction": "Lesen Sie den Text und die Aufgaben 6–10. Welche Lösung (a, b oder c) ist "
                       "jeweils richtig?",
    },
    MockSection.LESEN_3: {
        "title": "Leseverstehen, Teil 3", "skill": "lesen", "focus": "Selektives Verstehen",
        "first": 11, "items": 10, "points": 2.5, "answers": LETTERS[:12] + "x",
        "instruction": "Lesen Sie die Situationen 11–20 und die Anzeigen a–l. Finden Sie für jede "
                       "Situation die passende Anzeige. Sie können jede Anzeige nur einmal benutzen. "
                       # No count: telc names none, and a paper may have one or two x situations.
                       "Wenn zu einer Situation keine Anzeige passt, markieren Sie x.",
    },
    MockSection.SPRACHBAUSTEINE_1: {
        "title": "Sprachbausteine, Teil 1", "skill": "sprachbausteine", "focus": "Grammatik",
        "first": 21, "items": 10, "points": 1.5, "answers": "abc",
        "instruction": "Lesen Sie den Text und entscheiden Sie, welches Wort (a, b oder c) in die "
                       "Lücken 21–30 passt.",
    },
    MockSection.SPRACHBAUSTEINE_2: {
        "title": "Sprachbausteine, Teil 2", "skill": "sprachbausteine", "focus": "Wortschatz",
        "first": 31, "items": 10, "points": 1.5, "answers": LETTERS[:15],
        "instruction": "Lesen Sie den Text und entscheiden Sie, welches Wort (a–o) in die Lücken "
                       "31–40 passt. Sie können jedes Wort nur einmal benutzen. Nicht alle Wörter "
                       "passen in den Text.",
    },
    MockSection.HOEREN_1: {
        "title": "Hörverstehen, Teil 1", "skill": "hoeren", "focus": "Globalverstehen",
        "first": 41, "items": 5, "points": 5.0, "answers": "".join(TRUE_FALSE), "clips": 5,
        "plays": {"B1": 1, "B2": 1},
        "instruction": "Sie hören fünf kurze Nachrichten aus dem Radio. Entscheiden Sie beim Hören, "
                       "ob die Aussagen 41–45 richtig oder falsch sind.",
    },
    MockSection.HOEREN_2: {
        "title": "Hörverstehen, Teil 2", "skill": "hoeren", "focus": "Detailverstehen",
        "first": 46, "items": 10, "points": 2.5, "answers": "".join(TRUE_FALSE), "clips": 1,
        "plays": {"B1": 2, "B2": 1},
        "instruction": "Sie hören ein Gespräch aus dem Radio. Lesen Sie zuerst die Aussagen 46–55. "
                       "Entscheiden Sie beim Hören, ob die Aussagen richtig oder falsch sind.",
    },
    MockSection.HOEREN_3: {
        "title": "Hörverstehen, Teil 3", "skill": "hoeren", "focus": "Selektives Verstehen",
        "first": 56, "items": 5, "points": 5.0, "answers": "".join(TRUE_FALSE), "clips": 5,
        "plays": {"B1": 2, "B2": 1},
        "instruction": "Sie hören fünf kurze Texte (Ansagen, Durchsagen, Nachrichten auf dem "
                       "Anrufbeantworter). Entscheiden Sie, ob die Aussagen 56–60 richtig oder "
                       "falsch sind.",
    },
    MockSection.SCHREIBEN: {
        "title": "Schriftlicher Ausdruck", "skill": "schreiben", "focus": "Brief / E-Mail",
        "first": 0, "items": 0, "points": 0.0, "answers": "",
        "instruction": {
            # No word count: telc B1 gives none (80 words is a Goethe figure).
            "B1": "Schreiben Sie einen Brief oder eine E-Mail und gehen Sie auf alle vier Leitpunkte "
                  "ein. Bringen Sie die Punkte in eine sinnvolle Reihenfolge. Beginnen Sie mit Datum "
                  "und Anrede, schreiben Sie eine passende Einleitung und beenden Sie den Text mit "
                  "einem passenden Schluss und Gruß.",
            "B2": "Wählen Sie eine der beiden Aufgaben (A oder B) und schreiben Sie einen Brief "
                  "(mindestens 150 Wörter). Gehen Sie auf alle Leitpunkte ein und achten Sie auf "
                  "eine passende Einleitung, Reihenfolge und einen passenden Schluss.",
        },
    },
})

# What the generator is told per level and Teil: text kinds and lengths (words).
GENERATION: Mapping[ExamLevel, Mapping[MockSection, Mapping[str, Any]]] = freeze({
    ExamLevel.B1: {
        MockSection.LESEN_1: {"kinds": "short newspaper or magazine reports (Kurzmeldungen)", "words": (50, 100)},
        MockSection.LESEN_2: {"kinds": "a newspaper or magazine article about everyday life or a person",
                              "words": (300, 450)},
        MockSection.LESEN_3: {"kinds": "classified ads and notices (courses, flats, jobs, events, services)",
                              "words": (20, 50), "no_match": (1, 2)},
        MockSection.SPRACHBAUSTEINE_1: {"kinds": "a personal or semi-formal letter / e-mail", "words": (130, 200),
                                        "targets": "Konnektoren, Präpositionen, Relativpronomen, Modalverben, "
                                                   "Perfekt/Präteritum, Reflexivpronomen, Artikel und Endungen"},
        MockSection.SPRACHBAUSTEINE_2: {"kinds": "a semi-formal letter or a short informative text", "words": (130, 200),
                                        "targets": "Präpositionen, Konnektoren, Adverbien, feste Verbindungen"},
        MockSection.HOEREN_1: {"kinds": "short radio news items (one speaker each)", "words": (50, 90)},
        MockSection.HOEREN_2: {"kinds": "a radio interview with a guest about their everyday life or work",
                               "words": (550, 800)},
        MockSection.HOEREN_3: {"kinds": "announcements (station, shop, radio) and answering-machine messages",
                               "words": (35, 70)},
        # min_words None: telc B1 sets no length; the learner is never shown a target.
        MockSection.SCHREIBEN: {"kinds": "a personal or semi-formal letter / e-mail", "tasks": 1, "min_words": None},
    },
    ExamLevel.B2: {
        MockSection.LESEN_1: {"kinds": "short newspaper reports on society, work, science or culture",
                              "words": (80, 140)},
        MockSection.LESEN_2: {"kinds": "a longer newspaper or magazine article with opinions and details",
                              "words": (450, 650)},
        MockSection.LESEN_3: {"kinds": "ads and notices (further education, jobs, services, housing, events)",
                              "words": (30, 70), "no_match": (1, 2)},
        MockSection.SPRACHBAUSTEINE_1: {"kinds": "a formal letter (complaint, enquiry, application)", "words": (180, 260),
                                        "targets": "Konnektoren (zwar … aber, je … desto), Passiv, Konjunktiv II, "
                                                   "Relativpronomen, Präpositionen mit Genitiv, Nominalisierung, "
                                                   "Partizipialattribute, Verben mit Präpositionen"},
        MockSection.SPRACHBAUSTEINE_2: {"kinds": "a formal letter or an informative text", "words": (180, 260),
                                        "targets": "Nomen-Verb-Verbindungen, Präpositionen, Konnektoren, "
                                                   "formeller Wortschatz"},
        MockSection.HOEREN_1: {"kinds": "short radio news items on society, science or politics", "words": (70, 120)},
        MockSection.HOEREN_2: {"kinds": "a radio interview with an expert or a person with an unusual job",
                               "words": (700, 1000)},
        MockSection.HOEREN_3: {"kinds": "announcements, radio tips and answering-machine messages", "words": (50, 90)},
        MockSection.SCHREIBEN: {"kinds": "a formal or semi-formal letter (complaint, enquiry, request)",
                                "tasks": 2, "min_words": 150},
    },
})

# Everyday themes telc uses; each Teil of a paper gets a different one.
THEMES: Mapping[ExamLevel, tuple[str, ...]] = freeze({
    ExamLevel.B1: [
        "Wohnen und Nachbarschaft", "Arbeit und Beruf", "Gesundheit und Sport", "Reisen und Verkehr",
        "Einkaufen und Konsum", "Freizeit und Hobbys", "Familie und Freunde", "Essen und Trinken",
        "Schule, Kurse und Weiterbildung", "Umwelt und Natur", "Medien und Technik", "Feste und Feiern",
        "Behörden und Dienstleistungen", "Wetter und Jahreszeiten", "Kultur und Veranstaltungen",
    ],
    ExamLevel.B2: [
        "Arbeitswelt im Wandel", "Gesundheit und Ernährung", "Umwelt und Klimaschutz", "Wohnen in der Stadt",
        "Medien und Digitalisierung", "Bildung und Studium", "Mobilität und Verkehr", "Konsum und Werbung",
        "Gesellschaft und Zusammenleben", "Wissenschaft und Forschung", "Kultur und Kunst",
        "Ehrenamt und Engagement", "Tourismus und Reisen", "Sprachen und Integration", "Freizeit und Sport",
    ],
})

# Criteria of the Schriftlicher Ausdruck, each graded A–D by the evaluator.
WRITING_CRITERIA = freeze([
    {"id": "leitpunkte", "title": "I. Berücksichtigung der Leitpunkte",
     "look_for": "every Leitpunkt is addressed with relevant content; with grade D the whole letter scores 0"},
    {"id": "kommunikative_gestaltung", "title": "II. Kommunikative Gestaltung",
     "look_for": "text type and register (Anrede, Gruß, Sie/du), introduction and closing, logical order, "
                 "connectors between sentences"},
    {"id": "formale_richtigkeit", "title": "III. Formale Richtigkeit",
     "look_for": "grammar, spelling and word choice; errors that hinder understanding weigh most"},
])

WRITING_GRADES = freeze({
    "A": "fully appropriate", "B": "largely appropriate", "C": "partly appropriate", "D": "hardly or not appropriate",
})

# B1: what each criterion covers and what each grade means, paraphrasing the telc B1 rating
# scheme (Bewertungskriterien of the Übungstest). B2 keeps WRITING_CRITERIA / WRITING_GRADES.
WRITING_B1_DESCRIPTORS = freeze({
    "leitpunkte": {
        "covers": "how many of the four Leitpunkte are treated adequately in content (not merely mentioned)",
        "A": "all four", "B": "three", "C": "two", "D": "one or none (the whole letter then scores 0)",
    },
    "kommunikative_gestaltung": {
        "covers": "a sensible order of the Leitpunkte; sentences linked to each other; wording that suits "
                  "the content and the recipient; Adressatenbezug, which includes the date, the Anrede and "
                  "the Gruß / closing formula",
        "A": "appropriate in every respect", "B": "largely appropriate, small weaknesses",
        "C": "clear weaknesses in several respects", "D": "hardly appropriate",
    },
    "formale_richtigkeit": {
        "covers": "syntax, morphology (endings, forms) and spelling",
        "A": "no errors or only isolated ones",
        "B": "errors that do not impair understanding",
        "C": "errors at central points that considerably impair understanding",
        "D": "so many errors that the text is hardly understandable (the whole letter then scores 0)",
    },
})


def item_numbers(section: MockSection) -> range:
    spec = SECTIONS[section]
    return range(spec["first"], spec["first"] + spec["items"])


def section_max_score(section: MockSection) -> float:
    if section is MockSection.SCHREIBEN:
        return float(WRITING_MAX_SCORE)
    spec = SECTIONS[section]
    return spec["items"] * spec["points"]


def plays_for(section: MockSection, level: ExamLevel) -> int:
    return int(SECTIONS[section].get("plays", {}).get(level.value, 0))


def block_minutes(block: Mapping[str, Any], level: ExamLevel) -> int:
    minutes = block["minutes"]
    return int(minutes[level.value] if isinstance(minutes, Mapping) else minutes)


def instruction_for(section: MockSection, level: ExamLevel) -> str:
    text = SECTIONS[section]["instruction"]
    return str(text[level.value] if isinstance(text, Mapping) else text)
