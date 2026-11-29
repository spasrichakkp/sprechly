"""B2 speaking-practice tasks in the format of the telc B2 exam held at the Eurasia Institut.

This is the "eurasia" format. ``exam_b2_telc`` adds the standard telc B2 oral exam ("telc") as a second
format; ``B2_EXAM_TOPICS`` below holds both (every item has a ``variant``).

Source: telc_B2.pdf in the project root ("Mündlicher Ausdruck", ca. 15 minutes):
Teil 1 Über ein Thema sprechen (+ 1B Prüferfragen, + 1C Erläuterung eines Aspekts),
Teil 2 Smalltalk unter Kommilitonen, Teil 3 Gemeinsam etwas planen. The pass mark is
70 %. Practice aids, not the official exam or rubric.
"""

from collections.abc import Mapping
from typing import Any

from app.content.exam_b2_telc import merge_formats
from app.core.immutable import freeze

# B2 speaking practice in the format of the telc B2 exam held at the Eurasia Institut
# (telc_B2.pdf in the project root, "Mündlicher Ausdruck", ca. 15 minutes):
#   Teil 1  Über ein Thema sprechen (ca. 2 min) + 1B Prüferfragen (1–2 min)
#           + 1C Erläuterung eines Aspekts der Partnerpräsentation (ca. ½ min)
#   Teil 2  Mit Kommilitoninnen und Kommilitonen sprechen: Smalltalk aus einem Input (ca. 3 min)
#   Teil 3  Gemeinsam etwas planen (Hochschule; the PDF gives no time, 5 min here)
# The eight Teil 1 topics and the Teil 2/3 examples are taken word for word from the PDF;
# further Teil 2 inputs and Teil 3 tasks follow the same pattern. Mira is both the
# examiner and the partner (TN B). Practice only, not the official exam.
_EURASIA_PARTS: Mapping[str, Mapping[str, Any]] = {
    "1": {
        "title": "Teil 1: Über ein Thema sprechen",
        "short_title": "Teil 1: Über ein Thema sprechen",
        "briefing": [
            {"who": "du", "text": "1A: Halte ca. 2 Minuten lang deine Präsentation. Mira unterbricht dich nicht."},
            {"who": "mira", "text": "1B: Mira fragt als Prüferin zweimal nach."},
            {"who": "mira", "text": "1C: Mira präsentiert als deine Partnerin. Mach dir Notizen."},
            {"who": "du", "text": "Erkläre in ca. ½ Minute den genannten Punkt aus Miras Vortrag."},
        ],
        "subtitle": "Präsentation · Prüferfragen · Aspekt erläutern",
        # Backstop only: the server moves through 1A/1B/1C and ends Teil 1 itself.
        "duration_seconds": 480,
        "format": (
            "1A: Du sprichst ca. 2 Minuten ohne Unterbrechung über ein Thema (in der Prüfung hast du zwei "
            "zur Auswahl; die Stichpunkte sind Anregungen). Nach 2 Minuten stoppt dich die Prüferin. "
            "1B: Sie stellt dir zwei Fragen zu deiner Präsentation. 1C: Mira hält als deine Partnerin eine "
            "kurze Präsentation – mach dir Notizen, denn danach erläuterst du einen Aspekt daraus (ca. ½ Minute)."
        ),
        "select_label": "Thema auswählen:",
        "point_label": "Stichpunkt",
        "point_icon": "📝",
        "topics": [
            {
                "id": "b2_gutes_studium",
                "title": "Beschreiben Sie, wie Sie sich ein gutes Studium vorstellen.",
                "subpoints": ["Lehr- und Lernmethoden", "Stipendien", "Inhalte", "Freizeit"],
            },
            {
                "id": "b2_studienwahl",
                "title": "Beschreiben Sie die Ereignisse und Erfahrungen, die Ihre Studienwahl beeinflusst haben.",
                "subpoints": ["Stationen", "wichtige Personen", "Motivation", "Folgen"],
            },
            {
                "id": "b2_vorbild",
                "title": "Beschreiben Sie eine Person aus Ihrem Umfeld, die für Sie ein Vorbild ist.",
                "subpoints": ["Beziehung zu dieser Person", "Eigenschaften", "Einfluss auf Sie"],
            },
            {
                "id": "b2_bewerbung_studium",
                "title": "Beschreiben Sie das Vorgehen bei der Bewerbung für ein Studium oder eine Ausbildung für ein Land Ihrer Wahl.",
                "subpoints": ["Angebote finden", "Zugangsvoraussetzungen", "Bewerbungsunterlagen oder -gespräch"],
            },
            {
                "id": "b2_erfolgreiches_studium",
                "title": "Beschreiben Sie, worauf es bei einem erfolgreichen Studium ankommt.",
                "subpoints": ["Studiendauer", "Prüfungen", "Engagement", "Abschluss", "Karriere"],
            },
            {
                "id": "b2_akademischer_beruf",
                "title": "Beschreiben Sie einen akademischen Beruf Ihrer Wahl.",
                "subpoints": ["Voraussetzungen", "Ausbildung", "Tätigkeiten", "Karriere"],
            },
            {
                "id": "b2_nebenjob",
                "title": "Sie studieren und möchten sich einen Nebenjob suchen. Beschreiben Sie Ihre Vorgehensweise.",
                "subpoints": ["welcher Job", "Inhalte", "Bewerbung", "Aufgaben", "Umfang", "Gehalt"],
            },
            {
                "id": "b2_arbeitssuche",
                "title": "Sie haben Ihre Ausbildung und Ihr Studium abgeschlossen und suchen nun eine Arbeit. Beschreiben Sie Ihre Vorgehensweise.",
                "subpoints": ["Angebote finden", "Vorbereitung", "Bewerbungsphase"],
            },
        ],
        "redemittel_categories": [
            {
                "category": "1A · Einleitung & Aufbau",
                "phrases": [
                    "Ich möchte heute darüber berichten, wie …",
                    "Zuerst gehe ich auf … ein, danach auf … und zum Schluss auf …",
                    "Ein Punkt, der mir besonders wichtig ist, ist …",
                ],
            },
            {
                "category": "1A · Beschreiben & Erfahrungen",
                "phrases": [
                    "Aus eigener Erfahrung kann ich sagen, dass …",
                    "Entscheidend war für mich, dass …",
                    "Das hatte zur Folge, dass …",
                ],
            },
            {
                "category": "1A · Abschluss",
                "phrases": [
                    "Zusammenfassend lässt sich sagen, dass …",
                    "Damit bin ich am Ende meiner Ausführungen. Vielen Dank.",
                ],
            },
            {
                "category": "1B · Auf Prüferfragen antworten",
                "phrases": [
                    "Das ist eine gute Frage. Ich würde sagen, dass …",
                    "Wenn ich Sie richtig verstehe, möchten Sie wissen, ob …",
                    "Darüber habe ich ehrlich gesagt noch nicht nachgedacht, aber …",
                ],
            },
            {
                "category": "1C · Einen Aspekt erläutern",
                "phrases": [
                    "Mira hat gesagt, dass …",
                    "Damit meint sie, dass …",
                    "Besonders interessant fand ich den Punkt …, weil …",
                ],
            },
        ],
    },
    "2": {
        "title": "Teil 2: Mit Kommilitoninnen und Kommilitonen sprechen",
        "short_title": "Teil 2: Smalltalk unter Kommilitonen",
        "briefing": [
            {"who": "du", "text": "Eröffne das Pausengespräch mit deinem Satz und deiner Frage."},
            {"who": "mira", "text": "Mira reagiert, fragt nach und bringt ihr eigenes Thema ein."},
            {"who": "beide", "text": "Tauscht Erfahrungen aus und rundet das Gespräch freundlich ab."},
        ],
        "subtitle": "Pausengespräch aus einem Input",
        "duration_seconds": 180,
        "format": (
            "Ihr seid Kommilitonen in der Pause (ca. 3 Minuten, du). Jeder hat einen Input: Du beginnst "
            "das Gespräch mit deinem Satz und deiner Frage, Mira reagiert und bringt später ihren eigenen "
            "Input ein. Reagiere, erzähle von dir, frag nach und halte das Gespräch locker in Gang."
        ),
        "select_label": "Dein Input:",
        "point_label": "Tipp",
        "point_icon": "☕",
        "topics": [
            {
                "id": "b2_coffee_to_go",
                "title": "Ich liebe meinen Coffee to Go. Kaufst du auch gern Kaffee unterwegs?",
                "partner_input": "Ich müsste mal wieder mehr Sport machen. Was machst du denn für deine Gesundheit?",
                "subpoints": ["Mit deinem Input das Gespräch eröffnen", "Auf Miras Antwort reagieren und nachfragen", "Auf Miras Input eingehen", "Locker bleiben: eigene Erfahrungen erzählen"],
            },
            {
                "id": "b2_sport_gesundheit",
                "title": "Ich müsste mal wieder mehr Sport machen. Was machst du denn für deine Gesundheit?",
                "partner_input": "Ich liebe meinen Coffee to Go. Kaufst du auch gern Kaffee unterwegs?",
                "subpoints": ["Mit deinem Input das Gespräch eröffnen", "Auf Miras Antwort reagieren und nachfragen", "Auf Miras Input eingehen", "Locker bleiben: eigene Erfahrungen erzählen"],
            },
            {
                "id": "b2_mensa",
                "title": "Das Essen in der Mensa war heute echt lecker. Isst du oft in der Mensa?",
                "partner_input": "Ich suche gerade ein WG-Zimmer und finde einfach nichts. Wie wohnst du eigentlich?",
                "subpoints": ["Mit deinem Input das Gespräch eröffnen", "Auf Miras Antwort reagieren und nachfragen", "Auf Miras Input eingehen", "Locker bleiben: eigene Erfahrungen erzählen"],
            },
            {
                "id": "b2_wg_zimmer",
                "title": "Ich suche gerade ein WG-Zimmer und finde einfach nichts. Wie wohnst du eigentlich?",
                "partner_input": "Das Essen in der Mensa war heute echt lecker. Isst du oft in der Mensa?",
                "subpoints": ["Mit deinem Input das Gespräch eröffnen", "Auf Miras Antwort reagieren und nachfragen", "Auf Miras Input eingehen", "Locker bleiben: eigene Erfahrungen erzählen"],
            },
            {
                "id": "b2_bibliothek",
                "title": "In der Bibliothek kann ich mich viel besser konzentrieren als zu Hause. Wo lernst du am liebsten?",
                "partner_input": "Nächste Woche schreibe ich drei Klausuren und bin total gestresst. Wie bereitest du dich auf Prüfungen vor?",
                "subpoints": ["Mit deinem Input das Gespräch eröffnen", "Auf Miras Antwort reagieren und nachfragen", "Auf Miras Input eingehen", "Locker bleiben: eigene Erfahrungen erzählen"],
            },
            {
                "id": "b2_pruefungsstress",
                "title": "Nächste Woche schreibe ich drei Klausuren und bin total gestresst. Wie bereitest du dich auf Prüfungen vor?",
                "partner_input": "In der Bibliothek kann ich mich viel besser konzentrieren als zu Hause. Wo lernst du am liebsten?",
                "subpoints": ["Mit deinem Input das Gespräch eröffnen", "Auf Miras Antwort reagieren und nachfragen", "Auf Miras Input eingehen", "Locker bleiben: eigene Erfahrungen erzählen"],
            },
            {
                "id": "b2_semesterferien",
                "title": "Ich freue mich so auf die Semesterferien! Hast du schon Pläne?",
                "partner_input": "Ich fahre jeden Tag mit dem Fahrrad zur Uni, auch bei Regen. Wie kommst du denn hierher?",
                "subpoints": ["Mit deinem Input das Gespräch eröffnen", "Auf Miras Antwort reagieren und nachfragen", "Auf Miras Input eingehen", "Locker bleiben: eigene Erfahrungen erzählen"],
            },
            {
                "id": "b2_nebenjob_smalltalk",
                "title": "Ich arbeite neben dem Studium in einem Café. Hast du auch einen Nebenjob?",
                "partner_input": "Gestern habe ich die ganze Nacht eine Serie geschaut. Was schaust du gerade so?",
                "subpoints": ["Mit deinem Input das Gespräch eröffnen", "Auf Miras Antwort reagieren und nachfragen", "Auf Miras Input eingehen", "Locker bleiben: eigene Erfahrungen erzählen"],
            },
        ],
        "redemittel_categories": [
            {
                "category": "Gespräch eröffnen",
                "phrases": [
                    "Sag mal, …",
                    "Ich weiß nicht, wie es dir geht, aber …",
                ],
            },
            {
                "category": "Reagieren & Interesse zeigen",
                "phrases": [
                    "Echt? Das wusste ich gar nicht.",
                    "Das kann ich gut verstehen.",
                    "Ach, das geht mir genauso!",
                ],
            },
            {
                "category": "Nachfragen",
                "phrases": [
                    "Und wie machst du das genau?",
                    "Seit wann machst du das schon?",
                    "Was gefällt dir daran am meisten?",
                ],
            },
            {
                "category": "Von sich erzählen",
                "phrases": [
                    "Bei mir ist das ein bisschen anders: …",
                    "Früher habe ich …, aber inzwischen …",
                    "Ehrlich gesagt hätte ich gern mehr Zeit für …",
                ],
            },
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
        "subtitle": "Vorschläge machen & einen Plan entwickeln",
        "duration_seconds": 300,
        "format": (
            "Lies die Situation. Überlegt, wie es aussehen könnte, macht euch gegenseitig Vorschläge "
            "und entwickelt dann gemeinsam einen Plan. Die Stichpunkte helfen euch; „…“ heißt: "
            "eigene Punkte ergänzen."
        ),
        "select_label": "Planungsaufgabe auswählen:",
        "point_label": "Stichpunkt",
        "point_icon": "📋",
        "tasks": [
            {
                "id": "b2_konferenz_nachhaltigkeit",
                "title": "Eröffnungsveranstaltung einer internationalen Konferenz zum Thema „Nachhaltigkeit“",
                "situation": (
                    "An Ihrer Hochschule findet eine internationale Konferenz zum Thema „Nachhaltigkeit“ statt. "
                    "Sie sind für die Organisation der Eröffnungsveranstaltung verantwortlich."
                ),
                "subpoints": ["Wo genau durchführen?", "Wen einladen?", "Programm?", "…"],
            },
            {
                "id": "b2_erstsemester",
                "title": "Begrüßungstag für internationale Erstsemester",
                "situation": (
                    "An Ihrer Hochschule beginnen im Oktober viele internationale Studierende. Sie sollen "
                    "einen Begrüßungstag für die neuen Erstsemester organisieren."
                ),
                "subpoints": ["Wann und wo?", "Programm?", "Wer hilft mit?", "…"],
            },
            {
                "id": "b2_sommerfest",
                "title": "Sommerfest des Fachbereichs",
                "situation": (
                    "Ihr Fachbereich möchte zum Semesterende ein Sommerfest für Studierende und Lehrende "
                    "veranstalten. Sie gehören zum Organisationsteam."
                ),
                "subpoints": ["Wo genau feiern?", "Essen und Getränke?", "Programm?", "…"],
            },
            {
                "id": "b2_lerngruppe",
                "title": "Lerngruppe zur Prüfungsvorbereitung",
                "situation": (
                    "Am Ende des Semesters stehen schwierige Prüfungen an. Sie möchten mit Kommilitoninnen "
                    "und Kommilitonen eine Lerngruppe gründen."
                ),
                "subpoints": ["Wann und wie oft treffen?", "Wo lernen?", "Wie die Arbeit aufteilen?", "…"],
            },
            {
                "id": "b2_exkursion",
                "title": "Exkursion für Ihr Seminar",
                "situation": (
                    "Ihr Seminar soll eine eintägige Exkursion zu einem Unternehmen oder einer Institution "
                    "machen. Sie und Ihre Partnerin/Ihr Partner übernehmen die Planung."
                ),
                "subpoints": ["Wohin fahren?", "Anreise und Kosten?", "Programm vor Ort?", "…"],
            },
            {
                "id": "b2_karrieremesse",
                "title": "Infoabend „Berufseinstieg nach dem Studium“",
                "situation": (
                    "Die Studierendenvertretung möchte einen Infoabend zum Thema „Berufseinstieg nach dem "
                    "Studium“ anbieten. Sie sind für die Organisation zuständig."
                ),
                "subpoints": ["Wo genau durchführen?", "Wen einladen?", "Wie dafür werben?", "…"],
            },
        ],
        "redemittel_categories": [
            {
                "category": "Vorschläge machen",
                "phrases": [
                    "Ich schlage vor, dass wir …",
                    "Wie wäre es, wenn wir …?",
                    "Wir könnten zum Beispiel …",
                ],
            },
            {
                "category": "Auf Vorschläge reagieren",
                "phrases": [
                    "Das ist eine gute Idee, aber wir sollten auch bedenken, dass …",
                    "Da bin ich mir nicht so sicher, weil …",
                    "Wäre es nicht besser, wenn …?",
                ],
            },
            {
                "category": "Sich einigen",
                "phrases": [
                    "Gut, dann machen wir es so: …",
                    "Damit bin ich einverstanden, wenn …",
                    "Lass uns beide Ideen verbinden.",
                ],
            },
            {
                "category": "Plan festhalten",
                "phrases": [
                    "Halten wir fest: Die Veranstaltung findet … statt.",
                    "Du kümmerst dich um …, und ich übernehme …",
                    "Haben wir noch etwas vergessen?",
                ],
            },
        ],
    },
}


B2_EXAM_TOPICS: Mapping[str, Mapping[str, Any]] = freeze(merge_formats(_EURASIA_PARTS))
