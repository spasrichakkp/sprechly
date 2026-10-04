"""Mira Pedagogical Extraction Service for Real-Time Live Whiteboard Actions.

Extracts German sentence bracket (Satzklammer / V2 rule) structures,
color-coded noun genders (der/die/das), and preposition case triggers
from live spoken turns to orchestrate parallel whiteboard drawings while Mira speaks.
"""

import re

from pydantic import BaseModel


class BoardAction(BaseModel):
    action: str = "create_sticky"  # "create_sticky", "create_sentence_bracket", "highlight_item", "clear"
    item_id: str | None = None
    x: float = 120.0
    y: float = 150.0
    color: str = "#fef08a"
    title: str | None = None
    text: str = ""
    bracket_data: dict[str, str] | None = None


# Curated CEFR A2/B1/B2 German Nouns with Grammatical Gender & Plural Forms
GERMAN_NOUNS: dict[str, tuple[str, str, str, str, str]] = {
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
}

# Key German Grammatical Patterns
SEPARABLE_PREFIXES = {
    "ab", "an", "auf", "aus", "ein", "mit", "nach", "vor", "zu", "zurück", "zusammen", "vorbei"
}
MODAL_VERBS = {
    "muss", "musst", "müssen", "müsst", "musste", "mussten",
    "kann", "kannst", "können", "könnt", "konnte", "konnten",
    "will", "willst", "wollen", "wollt", "wollte", "wollten",
    "soll", "sollst", "sollen", "sollt", "sollte", "sollten",
    "darf", "darfst", "dürfen", "dürft", "durfte", "durften",
    "möchte", "möchtest", "möchten", "möchtet"
}
AUXILIARY_VERBS = {
    "habe", "hast", "hat", "haben", "habt", "hatte", "hatten",
    "bin", "bist", "ist", "sind", "seid", "war", "waren",
    "wurde", "wurden", "wird", "werden"
}
SUBORDINATE_CONJUNCTIONS = {"weil", "dass", "ob", "wenn", "obwohl", "da", "damit", "nachdem", "bevor"}


def extract_live_board_actions(
    spoken_text: str,
    user_speech: str = "",
    include_sentence_bracket: bool = True,
) -> list[BoardAction]:
    """Analyze a spoken turn and extract coordinated drawing actions for the Scratchpad (Tafel)."""
    actions: list[BoardAction] = []
    combined = (user_speech + " " + spoken_text).strip()
    words = [re.sub(r"[^\w]", "", w.lower()) for w in re.findall(r"\b\w+\b", combined)]

    # 1. German Satzklammer (Sentence Bracket: Vorfeld, V2, Mittelfeld, Satzende)
    # A transcript of Mira's own reply is not evidence that this sentence is the
    # learner's mistake. Live conversation therefore opts out of auto-brackets;
    # the learner can open a deliberate correction diagram from the exam report.
    sentences = re.split(r"[.!?]\s*", spoken_text.strip()) if include_sentence_bracket else []
    for s in sentences:
        s = s.strip()
        tokens = [t for t in s.split() if t]
        if len(tokens) < 3:
            continue

        # Look for Subordinate Clause first (weil, dass, wenn -> Verb at End)
        sub_idx = -1
        for i, tok in enumerate(tokens):
            clean = re.sub(r"[^\w]", "", tok.lower())
            if clean in SUBORDINATE_CONJUNCTIONS:
                sub_idx = i
                break

        if sub_idx >= 0 and sub_idx < len(tokens) - 2:
            conj = tokens[sub_idx]
            sub_tokens = tokens[sub_idx + 1:]
            actions.append(
                BoardAction(
                    action="create_sentence_bracket",
                    bracket_data={
                        "vorfeld": f"{conj} (Nebensatz-Einleitung)",
                        "verb": "⚠️ [Position 2 bleibt leer]",
                        "mittelfeld": " ".join(sub_tokens[:-1]),
                        "satzende": f"{sub_tokens[-1]} (Verb am Satzende!)",
                    },
                )
            )
            break

        # Look for Modal Verb + Infinitiv
        matched_modal = False
        for i, tok in enumerate(tokens):
            clean = re.sub(r"[^\w]", "", tok.lower())
            if clean in MODAL_VERBS and i > 0 and i < len(tokens) - 1:
                vorfeld = " ".join(tokens[:i])
                verb = tokens[i]
                satzende = tokens[-1]
                mittelfeld = " ".join(tokens[i + 1 : -1])
                actions.append(
                    BoardAction(
                        action="create_sentence_bracket",
                        bracket_data={
                            "vorfeld": vorfeld or "[Vorfeld / Subjekt]",
                            "verb": f"{verb} (Modalverb V2)",
                            "mittelfeld": mittelfeld or "—",
                            "satzende": f"{satzende} (Infinitiv am Satzende)",
                        },
                    )
                )
                matched_modal = True
                break
        if matched_modal:
            break

        # Look for Perfekt (Hilfsverb + Partizip II)
        matched_perfekt = False
        for i, tok in enumerate(tokens):
            clean = re.sub(r"[^\w]", "", tok.lower())
            if clean in AUXILIARY_VERBS and i > 0 and i < len(tokens) - 1:
                last_tok = re.sub(r"[^\w]", "", tokens[-1].lower())
                if (last_tok.startswith("ge") or last_tok.endswith("t") or last_tok.endswith("en")) and len(last_tok) >= 4:
                    vorfeld = " ".join(tokens[:i])
                    verb = tokens[i]
                    satzende = tokens[-1]
                    mittelfeld = " ".join(tokens[i + 1 : -1])
                    actions.append(
                        BoardAction(
                            action="create_sentence_bracket",
                            bracket_data={
                                "vorfeld": vorfeld or "[Vorfeld]",
                                "verb": f"{verb} (Hilfsverb V2)",
                                "mittelfeld": mittelfeld or "—",
                                "satzende": f"{satzende} (Partizip II)",
                            },
                        )
                    )
                    matched_perfekt = True
                    break
        if matched_perfekt:
            break

        # Look for Separable Verb (e.g. "Ich rufe dich morgen an.")
        last_clean = re.sub(r"[^\w]", "", tokens[-1].lower())
        if last_clean in SEPARABLE_PREFIXES and len(tokens) >= 3:
            vorfeld = tokens[0]
            verb = tokens[1]
            mittelfeld = " ".join(tokens[2:-1])
            actions.append(
                BoardAction(
                    action="create_sentence_bracket",
                    bracket_data={
                        "vorfeld": vorfeld,
                        "verb": f"{verb} (Finites Verb V2)",
                        "mittelfeld": mittelfeld or "—",
                        "satzende": f"{tokens[-1]} (Trennbares Präfix)",
                    },
                )
            )
            break

        # Standard V2 Main Clause if sentence has 3-8 tokens
        if len(tokens) >= 3 and len(actions) == 0:
            vorfeld = tokens[0]
            verb = tokens[1]
            mittelfeld = " ".join(tokens[2:])
            actions.append(
                BoardAction(
                    action="create_sentence_bracket",
                    bracket_data={
                        "vorfeld": vorfeld,
                        "verb": f"{verb} (Position 2 - V2 Regel)",
                        "mittelfeld": mittelfeld,
                        "satzende": ".",
                    },
                )
            )
            break

    # 2. German Noun Gender Card (der = blue, die = pink, das = green)
    found_noun = None
    for w in words:
        if w in GERMAN_NOUNS:
            found_noun = GERMAN_NOUNS[w]
            break

    if found_noun:
        art, nom, plur, genus, col = found_noun
        emoji = "🟦" if genus == "maskulin" else ("🟥" if genus == "feminin" else "🟩")
        actions.append(
            BoardAction(
                action="create_sticky",
                color=col,
                title=f"{emoji} {art} {nom} ({genus.capitalize()})",
                text=(
                    f"• Artikel: {art} (Genus: {genus})\n"
                    f"• Nomen: {nom}\n"
                    f"• Plural: die {plur}\n"
                    f"• B1-Tipp: Lerne Nomen immer mit Artikel und Plural!"
                ),
            )
        )

    # 3. Preposition & Case Triggers
    has_dativ_prep = any(p in words for p in ["mit", "nach", "aus", "zu", "bei", "von", "seit"])
    has_akk_prep = any(p in words for p in ["durch", "für", "ohne", "um", "gegen"])

    if has_dativ_prep and len(actions) < 2:
        actions.append(
            BoardAction(
                action="create_sticky",
                color="#bae6fd",
                title="💡 Dativ-Regel (Wem?)",
                text=(
                    "Feste Präpositionen mit DATIV:\n"
                    "• aus, bei, mit, nach, seit, von, zu\n\n"
                    "Artikel im Dativ:\n"
                    "• der/das ➔ dem\n"
                    "• die ➔ der\n"
                    "• Plural ➔ den (+ n)"
                ),
            )
        )
    elif has_akk_prep and len(actions) < 2:
        actions.append(
            BoardAction(
                action="create_sticky",
                color="#fef08a",
                title="💡 Akkusativ-Regel (Wen/Was?)",
                text=(
                    "Feste Präpositionen mit AKKUSATIV:\n"
                    "• bis, durch, für, gegen, ohne, um\n\n"
                    "Artikel im Akkusativ:\n"
                    "• nur Maskulin ändert sich:\n"
                    "  der ➔ den (einen)!"
                ),
            )
        )

    return actions
