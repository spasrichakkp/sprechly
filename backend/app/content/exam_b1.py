"""B1 speaking-practice tasks (telc / Eurasia Institut B1 orientation): Teil 1–3."""

from app.core.immutable import freeze

# Curated official Telc / Eurasia Institute B1 tasks and topics
B1_EXAM_TOPICS = freeze({
    "1": {
        "title": "Teil 1: Kontaktaufnahme / Sich kennenlernen",
        "short_title": "Teil 1: Kontaktaufnahme",
        "subtitle": "Sich kennenlernen & Fragen stellen",
        "duration_seconds": 120,
        "format": "Prüfungspartner stellen sich vor und stellen gegenseitig vertiefende Fragen.",
        "prompts": [
            {
                "label": "Name & Herkunft",
                "detail": "Woher kommst du? Wie lange lebst du schon hier?",
            },
            {
                "label": "Wohnort & Alltag",
                "detail": "Wie wohnst du (WG, eigene Wohnung)? Wie gefällt dir die Stadt?",
            },
            {
                "label": "Beruf & Ausbildung",
                "detail": "Was ist dein Beruf? Was machst du beruflich in Deutschland?",
            },
            {
                "label": "Sprachen & Deutschlernen",
                "detail": "Welche Sprachen sprichst du? Warum lernst du Deutsch?",
            },
            {
                "label": "Freizeit & Hobbys",
                "detail": "Was machst du am Wochenende oder nach der Arbeit gerne?",
            },
        ],
        "redemittel_categories": [
            {
                "category": "Herkunft & Ankunft",
                "phrases": [
                    "Ich komme ursprünglich aus … und lebe seit einem Jahr in Berlin.",
                    "Ich bin nach Deutschland gekommen, um als Software-Entwickler zu arbeiten.",
                    "Mein Heimatland ist …, aber hier gefällt es mir sehr gut.",
                ],
            },
            {
                "category": "Wohnen & Alltag",
                "phrases": [
                    "Ich wohne in einer ruhigen Wohnung in der Stadt.",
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
                    "Woher kommst du ursprünglich?",
                    "Wie lange lebst du schon hier in Deutschland?",
                    "Was machst du beruflich?",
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
        "duration_seconds": 300,
        "format": "Kandidat und Partnerin tauschen persönliche Erfahrungen aus, diskutieren Vor- und Nachteile und begründen ihre Meinung.",
        "topics": [
            {
                "id": "wohnen_stadt_land",
                "title": "Wohnen in der Großstadt oder auf dem Land?",
                "subpoints": [
                    "Persönliche Erfahrungen mit Stadt- oder Landleben schildern",
                    "Situation in deinem Heimatland vergleichen",
                    "Vor- und Nachteile (Miete, Verkehr, Ruhe, Kultur)",
                    "Eigene Meinung begründen und die Partnerin nach ihrer Meinung fragen",
                ],
            },
            {
                "id": "verkehr_auto_bahn",
                "title": "Öffentliche Verkehrsmittel vs. eigenes Auto",
                "subpoints": [
                    "Wie bist du täglich unterwegs (U-Bahn, Bus, Fahrrad, Auto)?",
                    "Verkehrssituation im Heimatland im Vergleich zu Deutschland",
                    "Vor- und Nachteile (Kosten, Umwelt, Pünktlichkeit, Flexibilität)",
                    "Zukunft des Verkehrs & eigene Präferenz",
                ],
            },
            {
                "id": "online_shopping",
                "title": "Einkaufen im Internet oder im Geschäft vor Ort?",
                "subpoints": [
                    "Was kaufst du am liebsten online und was im Laden?",
                    "Erfahrungen mit Lieferzeiten, Qualität und Rücksendungen",
                    "Vor- und Nachteile für Kunden und lokale Geschäfte",
                    "Deine persönliche Empfehlung",
                ],
            },
            {
                "id": "medien_buecher_filme",
                "title": "Bücher lesen oder Filme und Serien streamen?",
                "subpoints": [
                    "Welche Medien nutzt du in deiner Freizeit am liebsten?",
                    "Unterschied zwischen Buch lesen und Verfilmung schauen",
                    "Vorteile von Büchern für Sprache und Fantasie vs. Entspannung durch Filme",
                    "Empfehlung eines guten Buches oder einer Serie",
                ],
            },
            {
                "id": "ernaehrung_fastfood",
                "title": "Gesunde Ernährung vs. Fast Food im Alltag",
                "subpoints": [
                    "Kochst du selbst oder isst du oft unterwegs / in der Kantine?",
                    "Bedeutung von traditionellem Essen in deiner Kultur",
                    "Vor- und Nachteile von schnellem Essen bei wenig Zeit",
                    "Tipps für gesunde Ernährung als Berufstätiger",
                ],
            },
        ],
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
        "point_label": "Planungspunkt",
        "point_icon": "📋",
        "duration_seconds": 360,
        "format": "Prüfungspartner planen gemeinsam eine Aktivität, machen Vorschläge, reagieren auf Ideen und einigen sich auf einen Plan.",
        "tasks": [
            {
                "id": "abschiedsfeier",
                "title": "Abschiedsfeier für einen Kollegen organisieren",
                "subpoints": [
                    "Wann und wo soll die Feier stattfinden?",
                    "Essen und Getränke: Wer bringt was mit?",
                    "Geschenk für den Kollegen: Was schenken wir und wie viel darf es kosten?",
                    "Wer kümmert sich um Einladungen und Musik?",
                ],
            },
            {
                "id": "ausflug_deutschkurs",
                "title": "Einen Wochenendausflug für den Deutschkurs planen",
                "subpoints": [
                    "Wohin fahren wir (Museum, See, Park, andere Stadt)?",
                    "Verkehrsmittel: Mit Bahn, Bus oder Fahrrädern?",
                    "Aktivitäten und Programm vor Ort",
                    "Verpflegung und Schlechtwetter-Alternative",
                ],
            },
            {
                "id": "geschenk_lehrerin",
                "title": "Überraschungsgeschenk & Feier für die Lehrerin",
                "subpoints": [
                    "Was für ein Geschenk (Buch, Blumenstrauß, Fotobuch)?",
                    "Geld einsammeln: Wie viel pro Person und wer sammelt es?",
                    "Wann und wie überreichen wir die Überraschung?",
                    "Wer schreibt die Grußkarte auf Deutsch?",
                ],
            },
        ],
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
