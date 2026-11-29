"""B1 speaking-practice tasks (telc / Eurasia Institut B1 orientation): Teil 1–3.

The Teil 2 topics with their text cards and the Teil 3 planning tasks live in their own
modules (`teil2_themes`, `teil3_tasks`); each item has an `area` for the picker.
"""

from app.content.exam_b1.teil2_themes import TEIL2_TOPICS
from app.content.exam_b1.teil3_tasks import TEIL3_TASKS
from app.core.immutable import freeze

# Curated official Telc / Eurasia Institute B1 tasks and topics
B1_EXAM_TOPICS = freeze({
    "1": {
        "title": "Teil 1: Kontaktaufnahme / Sich kennenlernen",
        "short_title": "Teil 1: Kontaktaufnahme",
        "subtitle": "Sich kennenlernen & Fragen stellen",
        "briefing": [
            {"who": "beide", "text": "Mira begrüßt dich und fragt die Punkte vom Blatt, einen nach dem anderen."},
            {"who": "du", "text": "Antworte in ganzen Sätzen und erzähl ein bisschen mehr."},
            {"who": "du", "text": "Wenn Mira es sagt, fragst du sie zu den letzten Punkten."},
        ],
        "duration_seconds": 180,  # telc Deutsch B1: Teil 1 takes about three minutes
        "format": (
            "Ihr kennt euch noch nicht: Stellt euch gegenseitig Fragen zu den Punkten auf dem Blatt, "
            "der Reihe nach, und erzählt auch von euch."
        ),
        # The telc task sheet, in its order (gurmeets.pdf: telc's points plus Hobby and Ausland).
        # Mira asks them one at a time, starting with the name.
        "prompts": [
            {"label": "Name & Alter", "detail": "Wie heißt du? Wie alt bist du?"},
            {"label": "Herkunft", "detail": "Woher kommst du? Wie lange lebst du schon hier?"},
            {"label": "Wohnen", "detail": "Wie wohnst du (Wohnung, Haus, Garten …)?"},
            {"label": "Familie", "detail": "Erzähl von deiner Familie. Hast du Geschwister oder Kinder?"},
            {"label": "Schule & Deutsch lernen", "detail": "Wo bist du zur Schule gegangen? Wo hast du Deutsch gelernt?"},
            {"label": "Beruf", "detail": "Was machst du (Schule, Ausbildung, Beruf …)?"},
            {"label": "Sprachen", "detail": "Welche Sprachen sprichst du? Wie lange schon? Warum?"},
            {"label": "Hobbys & Freizeit", "detail": "Was machst du gern in deiner Freizeit?"},
            {"label": "Ausland", "detail": "Warst du schon mal im Ausland? Wo?"},
        ],
        "redemittel_categories": [
            {
                "category": "Herkunft & Ankunft",
                "phrases": [
                    "Ich heiße … und bin … Jahre alt.",
                    "Ich komme ursprünglich aus … und lebe seit einem Jahr in Berlin.",
                    "Ich bin nach Deutschland gekommen, um als Software-Entwickler zu arbeiten.",
                    "Mein Heimatland ist …, aber hier gefällt es mir sehr gut.",
                ],
            },
            {
                "category": "Wohnen & Alltag",
                "phrases": [
                    "Ich wohne in einer ruhigen Wohnung in der Stadt.",
                    "Ich bin verheiratet und habe zwei Kinder. / Ich habe einen Bruder und eine Schwester.",
                    "Die öffentlichen Verkehrsmittel sind hier sehr praktisch.",
                    "In meiner Freizeit koche ich gerne und erkunde die Umgebung.",
                ],
            },
            {
                "category": "Beruf & Deutschlernen",
                "phrases": [
                    "Von Beruf bin ich Software-Entwickler.",
                    "Ich lerne seit etwa sechs Monaten intensiv Deutsch für Beruf und Alltag.",
                    "Am Anfang war die deutsche Grammatik anspruchsvoll, aber jetzt klappt es immer besser.",
                ],
            },
            {
                "category": "Rückfragen an die Partnerin",
                "phrases": [
                    "Und wie ist das bei dir, Mira?",
                    "Wie heißt du? Woher kommst du?",
                    "Hast du Geschwister?",
                    "Was machst du beruflich?",
                    "Warst du schon mal im Ausland?",
                ],
            },
        ],
    },
    "2": {
        "title": "Teil 2: Ein Gespräch über ein Thema führen",
        "short_title": "Teil 2: Thema diskutieren",
        "subtitle": "Erfahrungen teilen & Meinung begründen",
        "select_label": "Prüfungsthema auswählen:",
        "point_label": "Diskussionspunkt",
        "point_icon": "💬",
        # telc Deutsch B1: Teil 2 and Teil 3 take about six minutes each for both partners.
        "briefing": [
            {"who": "du", "text": "Erzähl in eigenen Worten, was die Person auf deiner Karte denkt."},
            {"who": "mira", "text": "Mira fragt nach und stellt ihre Karte vor. Frag auch du nach."},
            {"who": "beide", "text": "Erzählt eigene Erfahrungen, begründet eure Meinung und zieht ein Fazit."},
        ],
        "duration_seconds": 360,
        "format": (
            "Jeder hat eine andere Karte: Eine Person sagt dort ihre Meinung zum Thema. Erzähl, was deine "
            "Person meint, hör zu, was Miras Person meint, sprecht über eure Erfahrungen und begründet eure Meinung."
        ),
        "topics": TEIL2_TOPICS,
        "redemittel_categories": [
            {
                "category": "Thema einleiten",
                "phrases": [
                    "Heute sprechen wir über das Thema...",
                    "Zu diesem Thema möchte ich zuerst sagen, dass...",
                    "Das ist eine sehr interessante und aktuelle Frage.",
                ],
            },
            {
                "category": "Eigene Erfahrung & Heimat",
                "phrases": [
                    "Aus meiner persönlichen Erfahrung kann ich berichten, dass...",
                    "Als ich noch in meinem Heimatland gelebt habe, war die Situation ganz anders.",
                    "In meinem Alltag in Deutschland nutze ich meistens...",
                ],
            },
            {
                "category": "Vor- und Nachteile abwägen",
                "phrases": [
                    "Ein großer Vorteil ist natürlich...",
                    "Ein wesentlicher Nachteil besteht darin, dass...",
                    "Einerseits spart man Geld, andererseits verliert man Zeit.",
                ],
            },
            {
                "category": "Meinung begründen & Partnerin fragen",
                "phrases": [
                    "Meiner Meinung nach ist es am besten, wenn...",
                    "Ich bin der festen Ansicht, dass...",
                    "Wie siehst du diesen Punkt, Mira?",
                    "Welche Erfahrungen hast du damit gemacht?",
                ],
            },
        ],
    },
    "3": {
        "title": "Teil 3: Gemeinsam etwas planen",
        "short_title": "Teil 3: Gemeinsam planen",
        "subtitle": "Vorschläge aushandeln & einigen",
        "select_label": "Planungsaufgabe auswählen:",
        "briefing": [
            {"who": "mira", "text": "Mira nennt die Aufgabe und macht den ersten Vorschlag."},
            {"who": "beide", "text": "Geht die Punkte durch: vorschlagen, abwägen, begründet widersprechen."},
            {"who": "du", "text": "Bestätige am Ende den Plan: wann, wo, wer macht was?"},
        ],
        "point_label": "Planungspunkt",
        "point_icon": "📋",
        "duration_seconds": 360,
        "format": "Prüfungspartner planen gemeinsam eine Aktivität, machen Vorschläge, reagieren auf Ideen und einigen sich auf einen Plan.",
        "tasks": TEIL3_TASKS,
        "redemittel_categories": [
            {
                "category": "Vorschläge unterbreiten",
                "phrases": [
                    "Ich schlage vor, dass wir uns am Samstag treffen.",
                    "Wie wäre es, wenn wir vorher einen Raum reservieren?",
                    "Wir könnten doch gemeinsam einkaufen gehen.",
                ],
            },
            {
                "category": "Zustimmen & Ergänzen",
                "phrases": [
                    "Das ist eine hervorragende Idee!",
                    "Da bin ich ganz deiner Meinung.",
                    "Genau, und zusätzlich könnten wir noch...",
                ],
            },
            {
                "category": "Ablehnen & Alternative anbieten",
                "phrases": [
                    "Das klingt gut, aber am Samstag habe ich leider keine Zeit.",
                    "Könnten wir stattdessen vielleicht am Sonntag planen?",
                    "Wäre es nicht besser, wenn wir vorher das Budget festlegen?",
                ],
            },
            {
                "category": "Aufgaben verteilen & Plan fixieren",
                "phrases": [
                    "Ich kümmere mich gern um die Getränke und die Musik.",
                    "Könntest du das Geschenk besorgen?",
                    "Halten wir das so fest: Wir treffen uns am Wochenende.",
                ],
            },
        ],
    },
})
