"""German word lists Mira uses to draw live board notes: nouns with gender and plural,
separable prefixes, modal and auxiliary verbs, subordinating conjunctions, and the
two preposition-case rule cards. Read-only: every table is frozen.
"""

from types import MappingProxyType

# Curated CEFR A2/B1/B2 German Nouns with Grammatical Gender & Plural Forms
GERMAN_NOUNS: MappingProxyType[str, tuple[str, str, str, str, str]] = MappingProxyType({
    # noun_lower: (article, capitalized_singular, plural_form, gender, color_hex)
    # Maskulin (#bae6fd - Blue)
    "termin": ("der", "Termin", "Termine", "maskulin", "#bae6fd"),
    "mietvertrag": ("der", "Mietvertrag", "Mietverträge", "maskulin", "#bae6fd"),
    "vermieter": ("der", "Vermieter", "Vermieter", "maskulin", "#bae6fd"),
    "beruf": ("der", "Beruf", "Berufe", "maskulin", "#bae6fd"),
    "partner": ("der", "Partner", "Partner", "maskulin", "#bae6fd"),
    "plan": ("der", "Plan", "Pläne", "maskulin", "#bae6fd"),
    "vorschlag": ("der", "Vorschlag", "Vorschläge", "maskulin", "#bae6fd"),
    "bahnhof": ("der", "Bahnhof", "Bahnhöfe", "maskulin", "#bae6fd"),
    "zug": ("der", "Zug", "Züge", "maskulin", "#bae6fd"),
    "supermarkt": ("der", "Supermarkt", "Supermärkte", "maskulin", "#bae6fd"),
    "kollege": ("der", "Kollege", "Kollegen", "maskulin", "#bae6fd"),
    "tisch": ("der", "Tisch", "Tische", "maskulin", "#bae6fd"),
    "kurs": ("der", "Kurs", "Kurse", "maskulin", "#bae6fd"),
    "urlaub": ("der", "Urlaub", "Urlaube", "maskulin", "#bae6fd"),
    "vertrag": ("der", "Vertrag", "Verträge", "maskulin", "#bae6fd"),
    "nachbar": ("der", "Nachbar", "Nachbarn", "maskulin", "#bae6fd"),

    # Feminin (#fbcfe8 - Pink/Red)
    "wohnung": ("die", "Wohnung", "Wohnungen", "feminin", "#fbcfe8"),
    "kaution": ("die", "Kaution", "Kautionen", "feminin", "#fbcfe8"),
    "arbeit": ("die", "Arbeit", "Arbeiten", "feminin", "#fbcfe8"),
    "prüfung": ("die", "Prüfung", "Prüfungen", "feminin", "#fbcfe8"),
    "präsentation": ("die", "Präsentation", "Präsentationen", "feminin", "#fbcfe8"),
    "partnerin": ("die", "Partnerin", "Partnerinnen", "feminin", "#fbcfe8"),
    "frage": ("die", "Frage", "Fragen", "feminin", "#fbcfe8"),
    "erfahrung": ("die", "Erfahrung", "Erfahrungen", "feminin", "#fbcfe8"),
    "meinung": ("die", "Meinung", "Meinungen", "feminin", "#fbcfe8"),
    "aufgabe": ("die", "Aufgabe", "Aufgaben", "feminin", "#fbcfe8"),
    "stadt": ("die", "Stadt", "Städte", "feminin", "#fbcfe8"),
    "zeit": ("die", "Zeit", "Zeiten", "feminin", "#fbcfe8"),
    "küche": ("die", "Küche", "Küchen", "feminin", "#fbcfe8"),
    "miete": ("die", "Miete", "Mieten", "feminin", "#fbcfe8"),
    "überweisung": ("die", "Überweisung", "Überweisungen", "feminin", "#fbcfe8"),
    "pause": ("die", "Pause", "Pausen", "feminin", "#fbcfe8"),
    "besichtigung": ("die", "Besichtigung", "Besichtigungen", "feminin", "#fbcfe8"),

    # Neutral (#bbf7d0 - Green)
    "zimmer": ("das", "Zimmer", "Zimmer", "neutral", "#bbf7d0"),
    "thema": ("das", "Thema", "Themen", "neutral", "#bbf7d0"),
    "gespräch": ("das", "Gespräch", "Gespräche", "neutral", "#bbf7d0"),
    "beispiel": ("das", "Beispiel", "Beispiele", "neutral", "#bbf7d0"),
    "wochenende": ("das", "Wochenende", "Wochenenden", "neutral", "#bbf7d0"),
    "essen": ("das", "Essen", "Essen", "neutral", "#bbf7d0"),
    "bad": ("das", "Bad", "Bäder", "neutral", "#bbf7d0"),
    "haus": ("das", "Haus", "Häuser", "neutral", "#bbf7d0"),
    "auto": ("das", "Auto", "Autos", "neutral", "#bbf7d0"),
    "problem": ("das", "Problem", "Probleme", "neutral", "#bbf7d0"),
    "ergebnis": ("das", "Ergebnis", "Ergebnisse", "neutral", "#bbf7d0"),
    "formular": ("das", "Formular", "Formulare", "neutral", "#bbf7d0"),
})


# Key German Grammatical Patterns
SEPARABLE_PREFIXES = frozenset({
    "ab", "an", "auf", "aus", "ein", "mit", "nach", "vor", "zu", "zurück", "zusammen", "vorbei"
})


MODAL_VERBS = frozenset({
    "muss", "musst", "müssen", "müsst", "musste", "mussten",
    "kann", "kannst", "können", "könnt", "konnte", "konnten",
    "will", "willst", "wollen", "wollt", "wollte", "wollten",
    "soll", "sollst", "sollen", "sollt", "sollte", "sollten",
    "darf", "darfst", "dürfen", "dürft", "durfte", "durften",
    "möchte", "möchtest", "möchten", "möchtet"
})


AUXILIARY_VERBS = frozenset({
    "habe", "hast", "hat", "haben", "habt", "hatte", "hatten",
    "bin", "bist", "ist", "sind", "seid", "war", "waren",
    "wurde", "wurden", "wird", "werden"
})


SUBORDINATE_CONJUNCTIONS = frozenset({"weil", "dass", "ob", "wenn", "obwohl", "da", "damit", "nachdem", "bevor"})


# Prepositions that always take one case and bring up its card ("bis" is listed on
# the Akkusativ card but does not bring it up).
DATIV_PREPOSITIONS = frozenset({"mit", "nach", "aus", "zu", "bei", "von", "seit"})
AKKUSATIV_PREPOSITIONS = frozenset({"durch", "für", "ohne", "um", "gegen"})

# (color, title, text) of the board cards that explain a preposition's case.
DATIV_RULE_CARD = (
    "#bae6fd",
    "💡 Dativ-Regel (Wem?)",
    "Feste Präpositionen mit DATIV:\n"
    "• aus, bei, mit, nach, seit, von, zu\n\n"
    "Artikel im Dativ:\n"
    "• der/das ➔ dem\n"
    "• die ➔ der\n"
    "• Plural ➔ den (+ n)",
)
AKKUSATIV_RULE_CARD = (
    "#fef08a",
    "💡 Akkusativ-Regel (Wen/Was?)",
    "Feste Präpositionen mit AKKUSATIV:\n"
    "• bis, durch, für, gegen, ohne, um\n\n"
    "Artikel im Akkusativ:\n"
    "• nur Maskulin ändert sich:\n"
    "  der ➔ den (einen)!",
)
GENUS_MARKERS = MappingProxyType({"maskulin": "🟦", "feminin": "🟥", "neutral": "🟩"})
