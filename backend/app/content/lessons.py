"""The lesson of each training level (Lektion tab), with hint-ladder exercises."""

from __future__ import annotations

from app.core.immutable import freeze
from app.models.mira import ExamLevel
from app.schemas.lessons import MiraExercise, MiraLesson
from app.schemas.tutor import HintLadder

B1_WOHNUNGSSUCHE_LESSON = MiraLesson(
    id="b1-berlin-wohnungssuche",
    level="B1",
    title="Wohnungssuche in Berlin: Die Besichtigung & das Anschreiben",
    communicative_goal="Eine Wohnung anfragen, den Besichtigungstermin vereinbaren und Fragen zu Miete und Nebenkosten stellen.",
    context="Als Software-Entwickler in Berlin suchst du eine 2-Zimmer-Wohnung und schreibst dem Vermieter Herr Schmidt eine formelle Anfrage.",
    vocabulary=[
        {"word": "die Warmmiete", "gender": "die", "translation": "rent including heating/utilities", "example": "Wie hoch ist die Warmmiete monatlich?"},
        {"word": "die Kaltmiete", "gender": "die", "translation": "basic rent excluding heating", "example": "Die Kaltmiete beträgt 850 Euro."},
        {"word": "die Kaution", "gender": "die", "translation": "security deposit (usually 3 cold rents)", "example": "Die Kaution muss vor der Schlüsselübergabe überwiesen werden."},
        {"word": "die Nebenkosten (Pl.)", "gender": "die", "translation": "additional operating/utility costs", "example": "In den Nebenkosten sind Wasser und Müllabfuhr enthalten."},
        {"word": "die Schufa-Auskunft", "gender": "die", "translation": "credit report required in Germany", "example": "Ich habe eine aktuelle positive Schufa-Auskunft beigefügt."},
        {"word": "der Gehaltsnachweis", "gender": "der", "translation": "proof of income / payslip", "example": "Als Software-Entwickler kann ich drei Gehaltsnachweise vorlegen."},
    ],
    exercises=[
        MiraExercise(
            id="ex-1",
            title="Wechselpräpositionen (Wohin vs. Wo)",
            instruction="Wähle die richtige Form für die Bewegung in einen Raum (Akkusativ) vs. Zustand im Raum (Dativ).",
            target_skill="Akkusativ / Dativ mit Wechselpräpositionen",
            question="Herr Schmidt zeigt die Wohnung: 'Kommen Sie bitte _____ (die Küche, Akk.)! Auf _____ (der Balkon, Dat.) haben Sie einen schönen Blick.'",
            options=[
                "in die Küche / auf dem Balkon",
                "in der Küche / auf den Balkon",
                "in die Küche / auf den Balkon",
                "in der Küche / auf dem Balkon"
            ],
            correct_answer="in die Küche / auf dem Balkon",
            hints=[
                HintLadder(step=1, type="grammar_clue", text="Regel: 'Wohin gehen wir?' verlangt Akkusativ (die Küche). 'Wo ist der Blick?' verlangt Dativ (auf dem Balkon, maskulin: der -> dem)."),
                HintLadder(step=2, type="structural_frame", text="Struktur: 'in + Akk. (die Küche)' und 'auf + Dat. (dem Balkon)'."),
                HintLadder(step=3, type="worked_example", text="Vollständiger Satz: 'Kommen Sie bitte in die Küche! Auf dem Balkon haben Sie einen schönen Blick.'")
            ],
            explanation="Bewegungsrichtung (Wohin? -> Akkusativ): 'in die Küche'. Ortsangabe / Zustand (Wo? -> Dativ): 'auf dem Balkon' (Balkon ist maskulin: der Balkon -> dem Balkon)."
        ),
        MiraExercise(
            id="ex-2",
            title="Höfliche Anfrage mit Konjunktiv II",
            instruction="Formuliere die Anfrage nach einem Besichtigungstermin besonders höflich (formeller B1-Register).",
            target_skill="Konjunktiv II (Höflichkeit)",
            question="Ergänze: 'Sehr geehrter Herr Schmidt, ich interessiere mich sehr für die Wohnung. _____ es möglich, diese Woche einen Besichtigungstermin zu vereinbaren?'",
            options=["Wäre", "Wird", "War", "Sein"],
            correct_answer="Wäre",
            hints=[
                HintLadder(step=1, type="grammar_clue", text="Verwende die höfliche Konjunktiv-II-Form von 'sein' (3. Person Singular)."),
                HintLadder(step=2, type="structural_frame", text="Struktur: 'Wäre es möglich...?'"),
                HintLadder(step=3, type="worked_example", text="'Wäre es möglich, diese Woche einen Besichtigungstermin zu vereinbaren?'")
            ],
            explanation="'Wäre es möglich...?' ist die gängigste und höflichste deutsche Wendung für offizielle Anfragen an Vermieter oder Behörden."
        ),
        MiraExercise(
            id="ex-3",
            title="Kausale Nebensätze mit 'weil' (Verb-Letzt-Stellung)",
            instruction="Setze das konjugierte Verb an die richtige Stelle im Nebensatz.",
            target_skill="Nebensatz-Wortstellung mit 'weil'",
            question="'Ich bewerbe mich um diese Wohnung, weil ich ab nächsten Monat als Software-Entwickler in Berlin _____.' (arbeiten)",
            options=["arbeite", "arbeiten werde", "bin am arbeiten", "werde arbeiten"],
            correct_answer="arbeite",
            hints=[
                HintLadder(step=1, type="grammar_clue", text="Im Nebensatz mit 'weil' steht das konjugierte Verb ganz am Ende."),
                HintLadder(step=2, type="structural_frame", text="... weil ich [Ergänzungen] arbeite."),
                HintLadder(step=3, type="worked_example", text="'... weil ich ab nächsten Monat als Software-Entwickler in Berlin arbeite.'")
            ],
            explanation="Kausale Subjunktionen wie 'weil' leiten einen Nebensatz ein: das finite Verb ('arbeite') steht an letzter Position."
        )
    ]
)


B2_HOMEOFFICE_LESSON = MiraLesson(
    id="b2-argumentieren-homeoffice",
    level="B2",
    title="Argumentieren im Beruf: Homeoffice – Pro und Contra",
    communicative_goal="Eine Position zu einem Arbeitsthema strukturiert vertreten, Gegenargumente aufgreifen und Hypothesen formulieren.",
    context="In deinem Team wird diskutiert, ob Homeoffice dauerhaft erlaubt werden soll. Du bereitest deine Argumente für das Teammeeting und die B2-Prüfung (Teil 2 Diskussion) vor.",
    vocabulary=[
        {"word": "die Vereinbarkeit", "gender": "die", "translation": "compatibility (e.g. of work and family)", "example": "Homeoffice verbessert die Vereinbarkeit von Beruf und Familie."},
        {"word": "der Arbeitsweg", "gender": "der", "translation": "commute (die Arbeitswege)", "example": "Ohne Arbeitsweg gewinne ich jeden Tag eine Stunde."},
        {"word": "die Erreichbarkeit", "gender": "die", "translation": "availability / being reachable", "example": "Die ständige Erreichbarkeit kann belastend sein."},
        {"word": "die Eigenverantwortung", "gender": "die", "translation": "personal responsibility", "example": "Im Homeoffice braucht man viel Eigenverantwortung."},
        {"word": "der Austausch", "gender": "der", "translation": "exchange (of ideas)", "example": "Der spontane Austausch im Büro fehlt mir."},
        {"word": "die Abgrenzung", "gender": "die", "translation": "separation / boundary", "example": "Die Abgrenzung zwischen Arbeit und Freizeit fällt manchen schwer."},
    ],
    exercises=[
        MiraExercise(
            id="b2-ex-1",
            title="Zweiteilige Konnektoren: zwar … aber",
            instruction="Wähle den Konnektor, der einen Vorteil einräumt und dann einen Nachteil nennt.",
            target_skill="Zweiteilige Konnektoren",
            question="'_____ spart man im Homeoffice viel Zeit, _____ oft fehlt der direkte Austausch mit dem Team.'",
            options=["Zwar / aber", "Entweder / oder", "Weder / noch", "Sowohl / als auch"],
            correct_answer="Zwar / aber",
            hints=[
                HintLadder(step=1, type="grammar_clue", text="Der Satz räumt erst etwas ein (Vorteil) und schränkt es dann ein (Nachteil)."),
                HintLadder(step=2, type="structural_frame", text="Struktur: 'Zwar + Verb …, aber …' – nach 'zwar' am Satzanfang steht das Verb direkt dahinter."),
                HintLadder(step=3, type="worked_example", text="'Zwar spart man im Homeoffice viel Zeit, aber oft fehlt der direkte Austausch mit dem Team.'"),
            ],
            explanation="'zwar … aber' räumt einen Punkt ein und widerspricht ihm teilweise – typisch für B2-Argumentationen. 'Zwar' steht im Vorfeld, deshalb folgt direkt das Verb (spart); 'aber' zählt nicht als Position, danach braucht der Satz ein eigenes Vorfeld (oft) vor dem Verb.",
        ),
        MiraExercise(
            id="b2-ex-2",
            title="Irreale Bedingung in der Vergangenheit (Konjunktiv II)",
            instruction="Formuliere, was passiert wäre, wenn es anders gekommen wäre.",
            target_skill="Konjunktiv II der Vergangenheit",
            question="'Wenn mein Arbeitgeber damals Homeoffice erlaubt _____, _____ ich nicht nach Berlin gezogen.'",
            options=["hätte / wäre", "hat / bin", "würde / wäre", "hätte / hätte"],
            correct_answer="hätte / wäre",
            hints=[
                HintLadder(step=1, type="grammar_clue", text="Es geht um eine Situation in der Vergangenheit, die nicht passiert ist: Konjunktiv II mit 'hätte' oder 'wäre' + Partizip II."),
                HintLadder(step=2, type="structural_frame", text="'erlauben' bildet das Perfekt mit 'haben', 'ziehen' (Ortswechsel) mit 'sein'."),
                HintLadder(step=3, type="worked_example", text="'Wenn mein Arbeitgeber damals Homeoffice erlaubt hätte, wäre ich nicht nach Berlin gezogen.'"),
            ],
            explanation="Irreale Vergangenheit: hätte/wäre + Partizip II. 'erlaubt hätte' (haben-Verb), 'wäre … gezogen' (Bewegung mit Ortswechsel → sein).",
        ),
        MiraExercise(
            id="b2-ex-3",
            title="Passiv mit Modalverb",
            instruction="Ergänze das Passiv mit Modalverb im Hauptsatz.",
            target_skill="Passiv mit Modalverb",
            question="'In vielen Firmen _____ die Arbeitszeit inzwischen digital _____.'",
            options=["muss / erfasst werden", "wird / erfassen", "muss / erfassen werden", "hat / erfasst worden"],
            correct_answer="muss / erfasst werden",
            hints=[
                HintLadder(step=1, type="grammar_clue", text="Wer erfasst die Arbeitszeit, ist unwichtig – also Passiv. Dazu kommt eine Pflicht: das Modalverb 'müssen'."),
                HintLadder(step=2, type="structural_frame", text="Struktur: Modalverb (Position 2) … Partizip II + 'werden' (Satzende)."),
                HintLadder(step=3, type="worked_example", text="'In vielen Firmen muss die Arbeitszeit inzwischen digital erfasst werden.'"),
            ],
            explanation="Passiv mit Modalverb: Modalverb konjugiert an Position 2, am Satzende Partizip II + Infinitiv 'werden' (erfasst werden).",
        ),
    ],
)


LESSONS_BY_LEVEL = freeze({ExamLevel.B1: B1_WOHNUNGSSUCHE_LESSON, ExamLevel.B2: B2_HOMEOFFICE_LESSON})
