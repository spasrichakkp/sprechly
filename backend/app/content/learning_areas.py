"""The learner's mistakes in seven learning areas, for the progress map ("Heute").

A mistake's category is either a Tafel category (``LiveErrorCategory`` values and the
typed-turn categories) or a free text from an exam evaluation ("B1-Prüfung: Kasus nach
Präposition"). Known categories map directly; a free text goes to the area whose keyword
it mentions first (the evaluation names the main problem first). Anything else is "other".
"""

from collections.abc import Mapping
from typing import Any

from app.core.immutable import freeze

OTHER_AREA = "sonstiges"

LEARNING_AREAS: tuple[Mapping[str, Any], ...] = freeze([
    {"id": "satzbau", "label": "Satzbau & Wortstellung",
     "categories": ["word_order", "clause_structure", "separable_verb", "negation"],
     "keywords": ["satzbau", "satzstellung", "satzstruktur", "satzklammer", "satzvollständig", "satzverbindung",
                  "wortstellung", "nebensatz", "v2", "verbposition", "verbstellung", "infinitiv", "frageform",
                  "verneinung", "trennbar", "fehlend", "objekt", "subjekt"]},
    {"id": "verben", "label": "Verbformen & Zeiten",
     "categories": ["verb_form", "auxiliary", "conjugation"],
     "keywords": ["verb", "konjug", "kongruenz", "perfekt", "präteritum", "partizip", "konjunktiv", "modalverb",
                  "hilfsverb", "zeitform"]},
    {"id": "kasus", "label": "Kasus & Präpositionen",
     "categories": ["case", "preposition"],
     "keywords": ["kasus", "dativ", "akkusativ", "genitiv", "nominativ", "präposition"]},
    {"id": "artikel", "label": "Artikel, Endungen & Plural",
     "categories": ["gender", "adjective_ending", "plural"],
     "keywords": ["artikel", "genus", "adjektiv", "endung", "plural", "numerus", "possessiv", "pronomen"]},
    {"id": "wortwahl", "label": "Wortwahl & Ausdruck",
     "categories": ["vocabulary", "register", "fluency"],
     "keywords": ["wortwahl", "wortschatz", "wortform", "redemittel", "ausdruck", "wendung", "verständlich",
                  "höflichkeit", "register"]},
    {"id": "schreibung", "label": "Rechtschreibung",
     "categories": ["spelling"],
     "keywords": ["schreibung", "rechtschreib", "großschreib", "kleinschreib"]},
    {"id": OTHER_AREA, "label": "Sonstiges", "categories": ["other", "grammar"], "keywords": []},
])
