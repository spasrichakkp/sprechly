"""B2 speaking practice in the format of the standard telc Deutsch B2 oral exam ("telc allgemein").

The second B2 format next to the Eurasia Institut one in ``exam_b2.py``; the learner picks it with
the format switch of the B2 exam module. Source: the project's telc B2 specification (Mündliche
Prüfung, pair exam of about 15 minutes): a 20-minute preparation with notes, an ungraded warm-up, then
Teil 1 Präsentation (an experience, ~1.5-2 min + follow-up questions, roles reverse), Teil 2 Diskussion
(one shared stimulus text, ~5 min), Teil 3 Gemeinsam etwas planen (~5 min). Each Teil is worth 25 of 75
points; at least 45 (60 %) are needed. The first three items of every Teil are the specification's
examples word for word; the others follow the same pattern. Mira plays the partner (candidate B).
Practice aids, not the official exam or rubric.

``merge_formats`` puts both formats into one Teil: every item carries ``variant`` ("eurasia" or
"telc"), and ``formats[variant]`` holds what the Teil card and task sheet show for that format.
"""

from collections.abc import Iterable, Mapping
from typing import Any

TELC = "telc"
EURASIA = "eurasia"
DEFAULT_FORMAT = EURASIA
PASS_PERCENTAGE_TELC = 60  # telc: at least 45 of 75 points in the oral exam

_PLAN_REDEMITTEL: tuple[Mapping[str, Any], ...] = (
    {"category": "Vorschläge machen",
     "phrases": ["Ich schlage vor, dass wir …", "Wie wäre es, wenn wir …?", "Wir könnten zum Beispiel …"]},
    {"category": "Auf Vorschläge reagieren",
     "phrases": ["Das ist eine gute Idee, aber wir sollten auch bedenken, dass …",
                 "Da bin ich mir nicht so sicher, weil …", "Wäre es nicht besser, wenn …?"]},
    {"category": "Sich einigen & Aufgaben verteilen",
     "phrases": ["Gut, dann machen wir es so: …", "Damit bin ich einverstanden, wenn …",
                 "Du kümmerst dich um …, und ich übernehme …"]},
)

# What the Teil card and the task sheet show per Teil for the telc format.
TELC_FORMATS: Mapping[str, Mapping[str, Any]] = {
    "1": {
        "title": "Teil 1: Über Erfahrungen sprechen",
        "short_title": "Teil 1: Über Erfahrungen sprechen",
        "briefing": [
            {"who": "du", "text": "Sprich ca. 1½–2 Minuten über deine Erfahrung. Sag am Ende „Ich bin fertig“."},
            {"who": "mira", "text": "Mira stellt dir zwei Rückfragen."},
            {"who": "mira", "text": "Rollenwechsel: Mira hält ihren eigenen Vortrag."},
            {"who": "du", "text": "Stell Mira zwei weiterführende Fragen."},
        ],
        "exam_briefing": [
            {"who": "du", "text": "Nenne dein Thema und sprich bis zu 1½ Minuten darüber. Am Ende: „Ich bin fertig“."},
            {"who": "mira", "text": "Mira stellt dir zwei Anschlussfragen."},
            {"who": "mira", "text": "Rollenwechsel: Mira hält ihren Vortrag."},
            {"who": "du", "text": "Stell Mira zwei weiterführende Fragen."},
        ],
        "subtitle": "Vortrag · Rückfragen · Rollenwechsel",
        "duration_seconds": 300,
        "format": (
            "In der Vorbereitung (20 Minuten, Stichpunkte erlaubt) wählst du ein Thema. Du sprichst ca. 1,5–2 "
            "Minuten zusammenhängend über eine konkrete Erfahrung und erklärst, warum sie wichtig war. Danach "
            "stellt Mira dir 1–2 Rückfragen. Dann tauscht ihr die Rollen: Mira hält ihren Vortrag, und du stellst "
            "ihr Rückfragen."
        ),
        "select_label": "Thema auswählen:",
        "point_label": "Stichpunkt",
        "point_icon": "📝",
        "redemittel_categories": [
            {"category": "Einleitung & Aufbau",
             "phrases": ["Ich möchte über … berichten, weil …", "Zuerst erzähle ich, wie …, dann …, und am Ende …",
                         "Besonders wichtig war für mich, dass …"]},
            {"category": "Erfahrungen beschreiben & bewerten",
             "phrases": ["Was mich dabei am meisten überrascht hat, war …", "Rückblickend würde ich sagen, dass …",
                         "Das hat mir gezeigt, dass …"]},
            {"category": "Rückfragen stellen & beantworten",
             "phrases": ["Wie genau ist das damals abgelaufen?", "Würdest du das noch einmal so machen?",
                         "Das ist eine berechtigte Frage. Ich würde sagen, dass …"]},
        ],
    },
    "2": {
        "title": "Teil 2: Diskussion",
        "short_title": "Teil 2: Diskussion",
        "briefing": [
            {"who": "du", "text": "Fasse kurz zusammen, worum es im Text geht, und sag deine Position."},
            {"who": "mira", "text": "Mira hält dagegen."},
            {"who": "beide", "text": "Diskutiert mit Argumenten und Beispielen und findet ein Fazit."},
        ],
        "exam_briefing": [
            {"who": "du", "text": "Äußere dich in höchstens einer Minute zum Text."},
            {"who": "mira", "text": "Mira sagt, wie sie das sieht."},
            {"who": "beide", "text": "Diskutiert bis zum Ende der Zeit: Argumente, Erfahrungen, Lösungen."},
        ],
        "subtitle": "Stellung nehmen · argumentieren · Fazit",
        "duration_seconds": 300,
        "format": (
            "Ihr bekommt denselben kurzen Text zu einem gesellschaftlichen Thema. Fasse das Kernproblem kurz zusammen "
            "und diskutiere dann ca. 5 Minuten mit Mira: eigene Position, Argumente mit Beispielen, direkt auf Miras "
            "Punkte eingehen (zustimmen mit Einschränkung, höflich widersprechen, Gegenfrage) und am Ende ein "
            "differenziertes Fazit."
        ),
        "select_label": "Diskussionsthema auswählen:",
        "point_label": "Aspekt",
        "point_icon": "⚖️",
        "redemittel_categories": [
            {"category": "Kernproblem zusammenfassen",
             "phrases": ["In dem Text geht es um die Frage, ob …", "Befürworter argumentieren, dass …, Kritiker hingegen …"]},
            {"category": "Position & Argumente",
             "phrases": ["Meiner Meinung nach …, denn …", "Ein überzeugendes Beispiel dafür ist …",
                         "Einerseits …, andererseits …"]},
            {"category": "Auf den Partner eingehen",
             "phrases": ["Da stimme ich dir teilweise zu, allerdings …", "Das sehe ich anders, weil …",
                         "Hast du schon bedacht, dass …?"]},
            {"category": "Fazit & Kompromiss",
             "phrases": ["Zusammenfassend lässt sich sagen, dass …", "Vielleicht könnten wir uns darauf einigen, dass …"]},
        ],
    },
    "3": {
        "title": "Teil 3: Gemeinsam etwas planen",
        "short_title": "Teil 3: Gemeinsam etwas planen",
        "briefing": [
            {"who": "mira", "text": "Mira nennt die Aufgabe und macht den ersten Vorschlag."},
            {"who": "beide", "text": "Geht die Punkte durch: vorschlagen, abwägen, begründet widersprechen."},
            {"who": "du", "text": "Bestätige am Ende den Plan: wann, wo, wer macht was?"},
        ],
        "exam_briefing": [
            {"who": "du", "text": "Mach den ersten Vorschlag."},
            {"who": "beide", "text": "Plant gemeinsam: vorschlagen, abwägen, widersprechen."},
            {"who": "beide", "text": "Einigt euch und verteilt die Aufgaben."},
        ],
        "subtitle": "Aushandeln · Kompromisse · Aufgaben verteilen",
        "duration_seconds": 300,
        "format": (
            "Ihr bekommt eine gemeinsame Aufgabe (ohne Vorbereitung) und plant ca. 5 Minuten zusammen: Ideen "
            "vorschlagen, Alternativen abwägen, Kompromisse finden und zum Schluss festlegen, wer was übernimmt. "
            "Die Stichpunkte sind die Punkte, über die ihr verhandelt."
        ),
        "select_label": "Planungsaufgabe auswählen:",
        "point_label": "Verhandlungspunkt",
        "point_icon": "📋",
        "redemittel_categories": [dict(category) for category in _PLAN_REDEMITTEL],
    },
}


def _topic(identifier: str, title: str, subpoints: list[str], partner_prompt: str = "") -> dict[str, Any]:
    return {"id": identifier, "variant": TELC, "title": title, "subpoints": subpoints, "partner_prompt": partner_prompt}


def _teil1_topics() -> list[dict[str, Any]]:
    # (id, prompt, cue points); the first three are the specification's examples word for word.
    rows = [
        ("b2t_buch_film",
         "Stellen Sie ein Buch vor, das Sie gelesen haben, oder einen Film, den Sie gesehen haben und der Sie "
         "besonders beeindruckt hat. Beschreiben Sie kurz den Inhalt und erklären Sie, warum Sie dieses Buch "
         "bzw. diesen Film weiterempfehlen würden.",
         ["kurzer Inhalt", "was Sie beeindruckt hat", "Weiterempfehlung"]),
        ("b2t_reise",
         "Berichten Sie von einer Reise oder einem längeren Aufenthalt in einer anderen Stadt oder einem anderen "
         "Land. Was haben Sie dort erlebt, was hat Sie überrascht und welche Erfahrungen nehmen Sie daraus mit?",
         ["Erlebnisse", "Überraschungen", "Erfahrungen, die Sie mitnehmen"]),
        ("b2t_entscheidung",
         "Sprechen Sie über eine wichtige Entscheidung in Ihrem Leben (z. B. Berufswahl, Studium, Umzug oder "
         "Erlernen einer Fremdsprache). Welche Gründe sprachen dafür, welche Schwierigkeiten gab es und wie "
         "bewerten Sie diese Entscheidung heute?",
         ["Gründe", "Schwierigkeiten", "Bewertung heute"]),
        ("b2t_person",
         "Berichten Sie von einer Person, die Sie in Ihrem Leben besonders geprägt hat. Wie haben Sie diese Person "
         "kennengelernt, was haben Sie von ihr gelernt und wie wirkt sich das heute auf Ihr Leben aus?",
         ["Kennenlernen", "was Sie gelernt haben", "Einfluss heute"]),
        ("b2t_herausforderung",
         "Erzählen Sie von einer großen Herausforderung in Beruf, Studium oder Alltag, die Sie gemeistert haben. "
         "Was war das Problem, wie sind Sie vorgegangen und was würden Sie heute anders machen?",
         ["das Problem", "Ihr Vorgehen", "was Sie heute anders machen würden"]),
        ("b2t_ehrenamt",
         "Berichten Sie von einem Ehrenamt, einem Projekt oder einer Gruppe, bei der Sie sich engagiert haben "
         "(oder gern engagieren würden). Warum ist Ihnen das wichtig und was bringt es Ihnen und anderen?",
         ["Aufgabe", "Motivation", "Nutzen für Sie und andere"]),
        ("b2t_kultur_fest",
         "Beschreiben Sie ein kulturelles Ereignis oder ein Fest, das Sie besonders beeindruckt hat. Was ist "
         "dabei passiert, wie haben Sie es erlebt und würden Sie anderen empfehlen, es zu besuchen?",
         ["Ablauf", "Ihr Erleben", "Empfehlung"]),
        ("b2t_lernen",
         "Sprechen Sie über eine Fähigkeit, die Sie sich selbst beigebracht haben (z. B. ein Instrument, eine "
         "Sportart, Programmieren). Wie sind Sie dabei vorgegangen, was war schwierig und was raten Sie anderen?",
         ["Vorgehen", "Schwierigkeiten", "Rat an andere"]),
    ]
    topics = [_topic(identifier, title, points) for identifier, title, points in rows]
    for index, topic in enumerate(topics):  # Mira's own talk is another prompt of the list
        topic["partner_prompt"] = topics[(index + 1) % len(topics)]["title"]
    return topics


def _discussion(identifier: str, title: str, text: str, aspects: list[str]) -> dict[str, Any]:
    return {"id": identifier, "variant": TELC, "title": title, "situation": text, "subpoints": aspects}


TELC_TEIL2: tuple[dict[str, Any], ...] = (
    _discussion(
        "b2t_vier_tage_woche", "Vier-Tage-Woche bei vollem Lohnausgleich",
        "Immer mehr Unternehmen testen derzeit die Vier-Tage-Woche bei gleichem Gehalt. Befürworter argumentieren, "
        "dass ausgeruhte Mitarbeiter motivierter und produktiver arbeiten und weniger oft krank werden. Kritiker "
        "hingegen befürchten steigende Personalkosten, Lieferengpässe und eine größere Belastung für kleine "
        "Betriebe, die Schichten nicht problemlos abdecken können.",
        ["Produktivität und Kosten", "Branchen (Büro/IT, Pflege, Handwerk)", "Work-Life-Balance"]),
    _discussion(
        "b2t_auto_innenstadt", "Verbot von Autos in Innenstädten",
        "Viele Großstädte planen, den privaten Autoverkehr aus den Stadtzentren zu verbannen, um Luftverschmutzung "
        "und Lärm zu senken und mehr Platz für Radwege und Fußgängerzonen zu schaffen. Einzelhändler und Pendler "
        "aus ländlichen Regionen warnen jedoch davor, dass Innenstädte ohne gute Anbindung aussterben könnten.",
        ["Umwelt und Lebensqualität", "Erreichbarkeit (Pendler, ältere Menschen)", "Einzelhandel"]),
    _discussion(
        "b2t_ki_bildung", "Künstliche Intelligenz an Schulen und Universitäten",
        "Seit KI-Programme in Sekundenschnelle Aufsätze schreiben und komplexe Aufgaben lösen können, diskutieren "
        "Bildungsexperten über deren Einsatz im Unterricht. Während die einen den verantwortungsvollen Umgang mit "
        "KI als unverzichtbare Zukunftskompetenz sehen, befürchten andere, dass Schüler das eigenständige Denken "
        "und Schreiben verlernen.",
        ["Medienkompetenz und kritisches Prüfen", "Prüfungsformate und Ehrlichkeit", "Grundlegende Fähigkeiten"]),
    _discussion(
        "b2t_homeoffice", "Homeoffice als Dauerlösung",
        "Viele Beschäftigte möchten auch nach der Pandemie überwiegend von zu Hause arbeiten, weil sie Zeit und "
        "Pendelkosten sparen. Arbeitgeber und Psychologen weisen darauf hin, dass der persönliche Austausch, der "
        "Teamgeist und die Einarbeitung neuer Kolleginnen und Kollegen darunter leiden können.",
        ["Zeit und Kosten", "Zusammenarbeit und Teamgeist", "Berufseinsteiger"]),
    _discussion(
        "b2t_soziale_medien_alter", "Altersgrenze für soziale Medien",
        "Mehrere Länder diskutieren, soziale Netzwerke erst ab 16 Jahren zu erlauben. Befürworter verweisen auf "
        "Suchtgefahr, Cybermobbing und Schlafmangel bei Jugendlichen. Gegner halten Verbote für kaum "
        "durchsetzbar und möchten stattdessen Medienbildung in Schule und Familie stärken.",
        ["Schutz von Jugendlichen", "Durchsetzbarkeit", "Medienbildung als Alternative"]),
    _discussion(
        "b2t_tempolimit", "Tempolimit auf Autobahnen",
        "In Deutschland gibt es auf vielen Autobahnabschnitten kein generelles Tempolimit. Befürworter einer "
        "Höchstgeschwindigkeit nennen weniger Unfälle und geringere Emissionen, Gegner betonen die persönliche "
        "Freiheit, die Zeitersparnis und die Bedeutung der Autoindustrie.",
        ["Sicherheit und Umwelt", "Freiheit und Zeit", "Wirtschaftliche Aspekte"]),
)


def _plan(identifier: str, title: str, situation: str, points: list[str]) -> dict[str, Any]:
    return {"id": identifier, "variant": TELC, "title": title, "situation": situation, "subpoints": points}


TELC_TEIL3: tuple[dict[str, Any], ...] = (
    _plan(
        "b2t_kulturabend", "Internationaler Kulturabend",
        "In Ihrer Sprachschule oder Ihrem Betrieb soll ein internationaler Kulturabend stattfinden, bei dem sich "
        "Teilnehmende aus verschiedenen Ländern besser kennenlernen können. Planen Sie gemeinsam diese Veranstaltung.",
        ["Termin und Ort", "Programm und Aktivitäten (Musik, Vorträge, Spiele)", "Essen und Getränke",
         "Einladung und Werbung", "Aufgabenverteilung zwischen Ihnen beiden"]),
    _plan(
        "b2t_abschied_kollege", "Abschiedsfeier und Geschenk für einen Kollegen",
        "Ein geschätzter Kollege wechselt nach zehn Jahren in eine andere Stadt. Sie beide wurden gebeten, eine "
        "kleine Abschiedsfeier im Büro und ein gemeinsames Geschenk zu organisieren.",
        ["Passendes Geschenk und Budget (Geld einsammeln)", "Zeitpunkt und Ablauf der Feier", "Verpflegung",
         "Rede oder Überraschung", "Wer übernimmt welche Aufgabe?"]),
    _plan(
        "b2t_wochenendausflug", "Wochenendausflug nach der B2-Prüfung",
        "Ihre Deutschkurs-Gruppe möchte nach der bestandenen B2-Prüfung gemeinsam einen Wochenendausflug "
        "unternehmen. Überlegen Sie gemeinsam, wie Sie diesen Ausflug organisieren.",
        ["Reiseziel (Stadt, Berge oder See)", "Anreise und Unterkunft", "Gemeinsame Aktivitäten vor Ort",
         "Kostenkalkulation", "Information und Anmeldung der Kursteilnehmenden"]),
    _plan(
        "b2t_nachbarschaftsfest", "Nachbarschaftsfest im Hof",
        "In Ihrem Wohnhaus soll im Sommer ein Fest für alle Nachbarn stattfinden, damit sich die Bewohner besser "
        "kennenlernen. Sie beide haben sich bereit erklärt, es zu organisieren.",
        ["Termin und Ort", "Essen, Getränke und Geschirr", "Programm für Kinder und Erwachsene",
         "Einladung der Nachbarn", "Aufgabenverteilung"]),
    _plan(
        "b2t_weiterbildungstag", "Weiterbildungstag im Betrieb",
        "Ihr Unternehmen möchte einen Weiterbildungstag für alle Mitarbeitenden anbieten. Sie beide sind Teil des "
        "Organisationsteams und planen den Tag gemeinsam.",
        ["Themen und Workshops", "Referentinnen und Referenten", "Zeitplan und Räume",
         "Kosten und Verpflegung", "Anmeldung und Information der Kolleginnen und Kollegen"]),
    _plan(
        "b2t_sprachcafe", "Sprachcafé für Neuankömmlinge",
        "Ihre Stadt möchte ein wöchentliches Sprachcafé für Neuankömmlinge einrichten, in dem Deutsch gesprochen "
        "und Kontakte geknüpft werden. Sie gehören zum Planungsteam.",
        ["Ort und Zeit", "Ablauf und Gesprächsthemen", "Freiwillige Helfer finden",
         "Werbung und Information", "Kosten und Ausstattung"]),
)


def merge_formats(eurasia: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Both formats in one Teil: tag the Eurasia items, add the telc items and the telc overrides.

    ``formats["eurasia"]`` is empty: the Teil's own fields are the Eurasia ones. The task sheet
    shows ``{**teil, **formats[format]}`` with the items of that format only.
    """
    telc_items = {"1": _teil1_topics(), "2": TELC_TEIL2, "3": TELC_TEIL3}
    merged: dict[str, dict[str, Any]] = {}
    for teil, part in eurasia.items():
        key = "topics" if "topics" in part else "tasks"
        own: Iterable[Mapping[str, Any]] = part[key]
        merged[teil] = {
            **part,
            key: [*({**item, "variant": EURASIA} for item in own), *telc_items[teil]],
            "formats": {EURASIA: {}, TELC: TELC_FORMATS[teil]},
        }
    return merged
