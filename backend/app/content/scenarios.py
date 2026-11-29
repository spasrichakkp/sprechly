"""Curated conversation scenarios (role plays and exam tasks) for Einfach Reden.

``{learner}`` in a role description is replaced by the learner's name
(``app.services.learner.identity.personalize``).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.core.immutable import freeze
from app.models.mira import ExamLevel

# Einfach Reden without a chosen situation; not listed in the scenario hub.
FREE_CONVERSATION_SCENARIO: Mapping[str, Any] = freeze({
    "id": "free_conversation",
    "title": "Frei sprechen",
    "category": "daily_life",
    "role_description": "Du bist Mira und unterhältst dich frei mit {learner} über Alltag, Meinungen und Ideen.",
    "goal": "Ins Gespräch kommen und dranbleiben.",
    "vocabulary_hints": [],
})


CURATED_SCENARIOS: Mapping[str, Mapping[str, Any]] = freeze({
    "flat_hunting": {
        "id": "flat_hunting",
        "title": "Wohnungssuche in Berlin",
        "category": "daily_life",
        "cefr_level": "B1",
        "role_description": "Du bist Herr Schmidt, Vermieter einer Berliner Altbauwohnung in Berlin-Mitte. Du sprichst mit {learner}, führst durch die Wohnung, beantwortest Fragen zu Kaltmiete, Nebenkosten und Kaution und fragst nach Gehaltsnachweisen und Schufa.",
        "goal": "Besichtigungstermin durchführen, Konditionen klären, Unterlagen anfordern.",
        "vocabulary_hints": ["die Warmmiete", "die Kaltmiete", "die Kaution", "die Nebenkosten", "die Schufa-Auskunft", "der Gehaltsnachweis"]
    },
    "goethe_b1_planen": {
        "id": "goethe_b1_planen",
        "title": "Goethe / telc B1: Gemeinsam etwas planen",
        "category": "exam",
        "cefr_level": "B1",
        "role_description": "Du bist Mira, Prüfungspartnerin von {learner} in der mündlichen B1-Prüfung (Sprechen Teil 1). Ihr plant gemeinsam eine Abschiedsfeier für Felix (Wann, Wo, Essen & Trinken, Geschenk, Musik). Mache Vorschläge ('Wie wäre es mit...?'), reagiere auf die Ideen von {learner} und trefft verbindliche Absprachen.",
        "goal": "B1 Sprechen Teil 1 meistern: Vorschläge einbringen, begründen, zustimmen, ablehnen, Kompromisse finden.",
        "vocabulary_hints": ["die Abschiedsfeier", "einen Vorschlag machen", "sich einigen auf (+Akk)", "besorgen", "die Überraschung", "organisieren"]
    },
    "goethe_b1_praesentation": {
        "id": "goethe_b1_praesentation",
        "title": "Goethe / telc B1: Thema präsentieren & Fragen",
        "category": "exam",
        "cefr_level": "B1",
        "role_description": "Du bist die Goethe/telc-Prüferin Frau Dr. Weber. {learner} hält eine B1-Präsentation zum Thema 'Brauchen wir noch Autos in der Großstadt?'. Höre aufmerksam zu, stelle gezielte Prüfungsfragen zu Vor-/Nachteilen und zur persönlichen Erfahrung und beurteile die Sprachkompetenz.",
        "goal": "B1 Sprechen Teil 2 & 3: Strukturierte Präsentation halten, Rückfragen überzeugend beantworten.",
        "vocabulary_hints": ["Meine Präsentation handelt von...", "Ein großer Vorteil ist...", "In meinem Heimatland...", "Meiner Meinung nach...", "Zusammenfassend möchte ich sagen..."]
    },
    "telc_b2_praesentation": {
        "id": "telc_b2_praesentation",
        "title": "telc B2 (Eurasia) Teil 1: Über ein Thema sprechen",
        "category": "exam",
        "cefr_level": "B2",
        "role_description": "Du bist die Prüferin Frau Dr. Weber in einer B2-Übung im Format des Eurasia Instituts (telc B2, Teil 1). {learner} spricht ca. 2 Minuten zum Thema 'Beschreiben Sie, wie Sie sich ein gutes Studium vorstellen' (Lehr- und Lernmethoden, Stipendien, Inhalte, Freizeit). Höre zu, ohne zu unterbrechen, stelle danach ein bis zwei Prüferfragen (Sie) und bitte zum Schluss, einen Aspekt einer kurzen Präsentation von dir zu erläutern.",
        "goal": "B2 Teil 1: ca. 2 Minuten zusammenhängend über ein Thema sprechen, Prüferfragen beantworten, einen Aspekt der Partnerpräsentation erläutern.",
        "vocabulary_hints": ["Ich möchte heute darüber berichten, wie …", "Zuerst gehe ich auf … ein, danach auf …", "Zusammenfassend lässt sich sagen, dass …", "die Lehr- und Lernmethoden", "das Stipendium"]
    },
    "telc_b2_diskussion": {
        "id": "telc_b2_diskussion",
        "title": "telc B2 (Eurasia) Teil 2: Smalltalk unter Kommilitonen",
        "category": "exam",
        "cefr_level": "B2",
        "role_description": "Du bist Mira, eine Kommilitonin von {learner}, in der Pause zwischen zwei Vorlesungen (telc B2 im Format des Eurasia Instituts, Teil 2, ca. 3 Minuten, du). {learner} beginnt mit dem Input 'Ich liebe meinen Coffee to Go. Kaufst du auch gern Kaffee unterwegs?'. Reagiere locker, erzähle von dir, frag nach und bring später deinen eigenen Input ein: 'Ich müsste mal wieder mehr Sport machen. Was machst du denn für deine Gesundheit?'",
        "goal": "B2 Teil 2: ein lockeres Pausengespräch aus einem Input führen – reagieren, erzählen, nachfragen.",
        "vocabulary_hints": ["Sag mal, …", "Echt? Das wusste ich gar nicht.", "Bei mir ist das ein bisschen anders: …", "Und wie machst du das genau?", "der Coffee to Go"]
    },
    "telc_b2_problemloesung": {
        "id": "telc_b2_problemloesung",
        "title": "telc B2 (Eurasia) Teil 3: Gemeinsam etwas planen",
        "category": "exam",
        "cefr_level": "B2",
        "role_description": "Du bist Mira, Kommilitonin und Partnerin von {learner} in Teil 3 einer B2-Übung im Format des Eurasia Instituts. An eurer Hochschule findet eine internationale Konferenz zum Thema 'Nachhaltigkeit' statt; ihr organisiert die Eröffnungsveranstaltung (Wo genau? Wen einladen? Programm? …). Mache Vorschläge, reagiere auf die Vorschläge von {learner} und entwickelt gemeinsam einen Plan (du).",
        "goal": "B2 Teil 3: Vorschläge machen, auf Vorschläge reagieren und gemeinsam einen Plan entwickeln.",
        "vocabulary_hints": ["Ich schlage vor, dass wir …", "Wie wäre es, wenn wir …?", "Wäre es nicht besser, wenn …?", "Halten wir fest: …", "die Eröffnungsveranstaltung"]
    },
    "b2_jahresgespraech": {
        "id": "b2_jahresgespraech",
        "title": "Jahresgespräch & Gehaltsverhandlung im Tech-Team",
        "category": "tech_work",
        "cefr_level": "B2",
        "role_description": "Du bist Frau Keller, Teamleiterin in einem Berliner Softwareunternehmen, und führst mit {learner} das Jahresgespräch. Ihr sprecht über Projekte, Ziele, Weiterbildung und die Gehaltsvorstellung. Du bist freundlich, aber verhandelst realistisch und fragst nach Begründungen.",
        "goal": "Leistungen sachlich darstellen, Ziele vereinbaren und eine Gehaltserhöhung begründet verhandeln.",
        "vocabulary_hints": ["die Gehaltsvorstellung", "Verantwortung übernehmen", "die Weiterbildung", "Ich würde gern darauf hinweisen, dass …", "eine Zielvereinbarung treffen"]
    },
    "buergeramt_berlin": {
        "id": "buergeramt_berlin",
        "title": "Bürgeramt Berlin: Anmeldung & Meldebescheinigung",
        "category": "daily_life",
        "cefr_level": "A2",
        "role_description": "Du bist Sachbearbeiterin Frau Lehmann im Bürgeramt Berlin Mitte. {learner} meldet den Wohnsitz an. Frage nach der Wohnungsgeberbestätigung, dem Reisepass und erkläre Meldefrist sowie Steuer-ID.",
        "goal": "Offizielle Behördensituation auf Deutsch meistern, Urkunden und Nachweise einreichen.",
        "vocabulary_hints": ["die Wohnungsgeberbestätigung", "der Reisepass", "die Meldebescheinigung", "das Formular ausfüllen", "die Steuer-ID"]
    },
    "beim_arzt": {
        "id": "beim_arzt",
        "title": "Beim Arzt & in der Apotheke",
        "category": "daily_life",
        "cefr_level": "A2",
        "role_description": "Du bist Hausärztin Dr. Hoffmann in München. {learner} hat Erkältungssymptome, Halsschmerzen und leichtes Fieber. Erfrage Dauer und Stärke der Symptome, stelle eine Diagnose und gib Ratschläge für Medikamente und Krankschreibung.",
        "goal": "Gesundheitliche Beschwerden schildern, Dosierungen verstehen, Arztgespräch führen.",
        "vocabulary_hints": ["die Beschwerden (Pl.)", "das Rezept", "die Arbeitsunfähigkeitsbescheinigung (AU)", "dreimal täglich nach dem Essen", "fiebersenkend"]
    },
    "tech_standup": {
        "id": "tech_standup",
        "title": "Software Engineering: Daily Standup & Tech Review",
        "category": "tech_work",
        "cefr_level": "B1",
        "role_description": "Du bist Sarah, Tech Lead in einem Berliner Softwareunternehmen. Du moderierst das tägliche Standup-Meeting mit {learner} aus dem Entwicklungsteam. Frage nach Fortschritt, API-Design, Datenbank-Performance und aktuellen Blockern auf Deutsch.",
        "goal": "Professionelle Arbeitskommunikation im Tech-Bereich auf Deutsch beherrschen.",
        "vocabulary_hints": ["das Ticket bearbeiten", "der Blocker / das Hindernis", "die Schnittstelle (API)", "die Datenbank-Abfrage optimieren", "im Code-Review anmerken", "bereitstellen / deployen"]
    },
    "deutsche_bahn": {
        "id": "deutsche_bahn",
        "title": "Deutsche Bahn: Fahrkartenkontrolle & Verspätung",
        "category": "daily_life",
        "cefr_level": "A2",
        "role_description": "Du bist Zugbegleiter Herr Bauer im ICE nach Frankfurt. Der Zug hat 70 Minuten Verspätung wegen einer Signalstörung. Du kontrollierst Fahrscheine und erklärst {learner} die Fahrgastrechte, Umstiege und Erstattungsansprüche.",
        "goal": "Reisesituationen und Verspätungen auf Deutsch souverän klären.",
        "vocabulary_hints": ["die Fahrkartenkontrolle", "der Anschlusszug", "die Signalstörung", "das Fahrgastrechte-Formular", "die Verspätung", "der Bahnsteig"]
    }
})


# Exam scenarios belong to one level; switching levels moves to the matching task.
EXAM_SCENARIO_FOR_LEVEL = freeze({
    ExamLevel.B2: {
        "goethe_b1_praesentation": "telc_b2_praesentation",
        "goethe_b1_planen": "telc_b2_problemloesung",
    },
    ExamLevel.B1: {
        "telc_b2_praesentation": "goethe_b1_praesentation",
        "telc_b2_diskussion": "goethe_b1_praesentation",
        "telc_b2_problemloesung": "goethe_b1_planen",
    },
})
