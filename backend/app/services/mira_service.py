"""Pedagogical engine and teaching service for Mira AI German Teacher."""
from __future__ import annotations
import re
import json
from typing import Any
from datetime import datetime, UTC
from pydantic import BaseModel, Field
from loguru import logger
import httpx
from app.core.config import settings


class CorrectionItem(BaseModel):
    original: str
    corrected: str
    reason: str
    category: str  # "case", "gender", "word_order", "vocabulary", "preposition", "register"
    retry_question: str


class HintLadder(BaseModel):
    step: int = Field(ge=1, le=3)
    type: str  # "grammar_clue", "structural_frame", "worked_example"
    text: str


from app.services.mira_pedagogy import BoardAction, extract_live_board_actions


class MiraTurnResponse(BaseModel):
    german_text: str
    english_translation: str
    explanation_text: str | None = None
    explanation_language: str = "en"
    avatar_mood: str = "neutral"  # "neutral", "happy", "thoughtful"
    avatar_state: str = "speaking"  # "speaking", "listening", "thinking", "idle"
    corrections: list[CorrectionItem] = []
    hint: HintLadder | None = None
    board_actions: list[BoardAction] = []
    next_action: str | None = None
    completed: bool = False
    conversation_id: int | None = None


class MiraExercise(BaseModel):
    id: str
    title: str
    instruction: str
    target_skill: str
    question: str
    options: list[str] = []
    correct_answer: str
    hints: list[HintLadder]
    explanation: str


class MiraLesson(BaseModel):
    id: str
    level: str
    title: str
    communicative_goal: str
    context: str
    vocabulary: list[dict[str, str]]
    exercises: list[MiraExercise]


CURATED_SCENARIOS: dict[str, dict[str, Any]] = {
    "flat_hunting": {
        "id": "flat_hunting",
        "title": "Wohnungssuche in Berlin",
        "category": "daily_life",
        "cefr_level": "B1",
        "role_description": "Du bist Herr Schmidt, Vermieter einer Berliner Altbauwohnung in Berlin-Mitte. Du sprichst mit Sahil, führst ihn durch die Wohnung, beantwortest Fragen zu Kaltmiete, Nebenkosten und Kaution und fragst nach Gehaltsnachweisen und Schufa.",
        "goal": "Besichtigungstermin durchführen, Konditionen klären, Unterlagen anfordern.",
        "vocabulary_hints": ["die Warmmiete", "die Kaltmiete", "die Kaution", "die Nebenkosten", "die Schufa-Auskunft", "der Gehaltsnachweis"]
    },
    "goethe_b1_planen": {
        "id": "goethe_b1_planen",
        "title": "Goethe / telc B1: Gemeinsam etwas planen",
        "category": "exam",
        "cefr_level": "B1",
        "role_description": "Du bist Mira, Prüfungspartnerin von Sahil in der mündlichen B1-Prüfung (Sprechen Teil 1). Ihr plant gemeinsam eine Abschiedsfeier für Felix (Wann, Wo, Essen & Trinken, Geschenk, Musik). Mache Vorschläge ('Wie wäre es mit...?'), reagiere auf Sahils Ideen und trefft verbindliche Absprachen.",
        "goal": "B1 Sprechen Teil 1 meistern: Vorschläge einbringen, begründen, zustimmen, ablehnen, Kompromisse finden.",
        "vocabulary_hints": ["die Abschiedsfeier", "einen Vorschlag machen", "sich einigen auf (+Akk)", "besorgen", "die Überraschung", "organisieren"]
    },
    "goethe_b1_praesentation": {
        "id": "goethe_b1_praesentation",
        "title": "Goethe / telc B1: Thema präsentieren & Fragen",
        "category": "exam",
        "cefr_level": "B1",
        "role_description": "Du bist die Goethe/telc-Prüferin Frau Dr. Weber. Sahil hält eine B1-Präsentation zum Thema 'Brauchen wir noch Autos in der Großstadt?'. Höre aufmerksam zu, stelle gezielte Prüfungsfragen zu Vor-/Nachteilen und seiner persönlichen Erfahrung und beurteile die Sprachkompetenz.",
        "goal": "B1 Sprechen Teil 2 & 3: Strukturierte Präsentation halten, Rückfragen überzeugend beantworten.",
        "vocabulary_hints": ["Meine Präsentation handelt von...", "Ein großer Vorteil ist...", "In meinem Heimatland...", "Meiner Meinung nach...", "Zusammenfassend möchte ich sagen..."]
    },
    "buergeramt_berlin": {
        "id": "buergeramt_berlin",
        "title": "Bürgeramt Berlin: Anmeldung & Meldebescheinigung",
        "category": "daily_life",
        "cefr_level": "A2",
        "role_description": "Du bist Sachbearbeiterin Frau Lehmann im Bürgeramt Berlin Mitte. Sahil meldet seinen Wohnsitz an. Frage nach der Wohnungsgeberbestätigung, dem Reisepass und erkläre Meldefrist sowie Steuer-ID.",
        "goal": "Offizielle Behördensituation auf Deutsch meistern, Urkunden und Nachweise einreichen.",
        "vocabulary_hints": ["die Wohnungsgeberbestätigung", "der Reisepass", "die Meldebescheinigung", "das Formular ausfüllen", "die Steuer-ID"]
    },
    "beim_arzt": {
        "id": "beim_arzt",
        "title": "Beim Arzt & in der Apotheke",
        "category": "daily_life",
        "cefr_level": "A2",
        "role_description": "Du bist Hausärztin Dr. Hoffmann in München. Sahil hat Erkältungssymptome, Halsschmerzen und leichtes Fieber. Erfrage Dauer und Stärke der Symptome, stelle eine Diagnose und gib Ratschläge für Medikamente und Krankschreibung.",
        "goal": "Gesundheitliche Beschwerden schildern, Dosierungen verstehen, Arztgespräch führen.",
        "vocabulary_hints": ["die Beschwerden (Pl.)", "das Rezept", "die Arbeitsunfähigkeitsbescheinigung (AU)", "dreimal täglich nach dem Essen", "fiebersenkend"]
    },
    "tech_standup": {
        "id": "tech_standup",
        "title": "Software Engineering: Daily Standup & Tech Review",
        "category": "tech_work",
        "cefr_level": "B1",
        "role_description": "Du bist Sarah, Tech Lead in einem Berliner Softwareunternehmen. Du moderierst das tägliche Standup-Meeting mit Sahil (Backend & AI Engineer). Frage nach Fortschritt, API-Design, Datenbank-Performance und aktuellen Blockern auf Deutsch.",
        "goal": "Professionelle Arbeitskommunikation im Tech-Bereich auf Deutsch beherrschen.",
        "vocabulary_hints": ["das Ticket bearbeiten", "der Blocker / das Hindernis", "die Schnittstelle (API)", "die Datenbank-Abfrage optimieren", "im Code-Review anmerken", "bereitstellen / deployen"]
    },
    "deutsche_bahn": {
        "id": "deutsche_bahn",
        "title": "Deutsche Bahn: Fahrkartenkontrolle & Verspätung",
        "category": "daily_life",
        "cefr_level": "A2",
        "role_description": "Du bist Zugbegleiter Herr Bauer im ICE nach Frankfurt. Der Zug hat 70 Minuten Verspätung wegen einer Signalstörung. Du kontrollierst Fahrscheine und erklärst Sahil seine Fahrgastrechte, Umstiege und Erstattungsansprüche.",
        "goal": "Reisesituationen und Verspätungen auf Deutsch souverän klären.",
        "vocabulary_hints": ["die Fahrkartenkontrolle", "der Anschlusszug", "die Signalstörung", "das Fahrgastrechte-Formular", "die Verspätung", "der Bahnsteig"]
    }
}


def is_punjabi_query(text: str) -> bool:
    """Detect if text contains Gurmukhi script or typical Punjabi grammatical query words."""
    if re.search(r"[\u0A00-\u0A7F]", text):
        return True
    lower = text.lower()
    punjabi_markers = [
        "kyu", "kyun", "kithon", "kive", "kiven", "hunda", "hundi", "hunde",
        "karak", "samjhao", "dasso", "daso", "vich", "aithe", "othe", "naal",
        "kehra", "kehri", "kiddan", "kida", "ch lagya", "ch kyu", "daso na"
    ]
    return any(m in lower for m in punjabi_markers)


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


class MiraPedagogicalService:
    """Core pedagogical engine managing Mira's character responses and learning loops."""

    def __init__(self) -> None:
        self.b1_lesson = B1_WOHNUNGSSUCHE_LESSON

    def analyze_german_text(self, text: str, context: str = "") -> list[CorrectionItem]:
        """Detect common grammatical errors, case/gender confusion, and word order issues."""
        corrections: list[CorrectionItem] = []
        cleaned = text.strip()
        lower = cleaned.lower()

        # Check 1: 'warten auf' takes Accusative, not Dative
        if "warte auf dem" in lower or "warten auf dem" in lower:
            corrections.append(
                CorrectionItem(
                    original="warte auf dem",
                    corrected="warte auf den",
                    reason="Die Präposition 'auf' mit 'warten' verlangt immer den Akkusativ (maskulin: der -> den).",
                    category="case",
                    retry_question="Kannst du sagen: 'Ich warte auf _____ (der Vermieter)' im Akkusativ?"
                )
            )

        # Check 2: 'interessieren für' takes Accusative
        if "interessiere mich an" in lower or "interessiere für dem" in lower:
            corrections.append(
                CorrectionItem(
                    original=cleaned,
                    corrected=cleaned.replace("interessiere mich an", "interessiere mich für").replace("für dem", "für die"),
                    reason="Das reflexive Verb 'sich interessieren' verlangt die Präposition 'für' + Akkusativ.",
                    category="preposition",
                    retry_question="Probiere noch einmal: 'Ich interessiere mich _____ (die Wohnung)'."
                )
            )

        # Check 3: 'weil' verb order (verb should be at end)
        weil_match = re.search(r"weil\s+([a-zA-ZäöüÄÖÜß]+)\s+(bin|habe|arbeite|wohne)\s+([^.!?]+)", cleaned, re.IGNORECASE)
        if weil_match:
            subj, verb, rest = weil_match.groups()
            reordered = f"weil {subj} {rest.strip()} {verb}"
            corrections.append(
                CorrectionItem(
                    original=weil_match.group(0),
                    corrected=reordered,
                    reason="Im Nebensatz mit 'weil' wandert das konjugierte Verb an das Satzende (Verb-Letzt-Stellung).",
                    category="word_order",
                    retry_question=f"Versuche es mit dem Verb am Ende: '{reordered}'."
                )
            )

        # Check 4: Dative plural missing -n (e.g. mit die Kollegen -> mit den Kollegen)
        if "mit die kollegen" in lower or "mit der kollegen" in lower:
            corrections.append(
                CorrectionItem(
                    original="mit die Kollegen",
                    corrected="mit den Kollegen",
                    reason="Die Präposition 'mit' verlangt immer den Dativ (Plural: den + -n).",
                    category="case",
                    retry_question="Kannst du den Satz mit 'mit den Kollegen' wiederholen?"
                )
            )

        # Check 5: Formal address capitalized 'Sie/Ihnen/Ihr'
        if "wie geht es ihnen?" in lower or "können sie mir helfen" in lower:
            if " ihnen?" in cleaned or " sie " in cleaned:
                corrections.append(
                    CorrectionItem(
                        original=cleaned,
                        corrected=cleaned.replace("ihnen", "Ihnen").replace("sie", "Sie"),
                        reason="Das formelle 'Sie' und 'Ihnen' wird im Deutschen immer großgeschrieben.",
                        category="register",
                        retry_question="Achte auf die Großschreibung der Höflichkeitsform: 'Wie geht es Ihnen?'"
                    )
                )

        return corrections

    async def generate_turn(
        self,
        user_text: str,
        mode: str = "conversation",
        scenario: str = "flat_hunting",
        scenario_details: dict[str, Any] | None = None,
        sahil_level: str = "B1",
        character_tone: str = "warm_demanding",
        explanation_language: str = "en",
        history: list[dict[str, str]] | None = None,
        learner_context: str | None = None,
        openrouter_api_key: str | None = None,
        openrouter_model: str | None = None
    ) -> MiraTurnResponse:
        """
        Generate Mira's teaching response matching CEFR level, correction mode, scenario, and personality.
        Attempts LLM generation if available; falls back cleanly to deterministic pedagogical rules.
        """
        corrections = self.analyze_german_text(user_text, context=scenario)

        # Resolve active scenario configuration
        active_scenario = scenario_details or CURATED_SCENARIOS.get(scenario) or {
            "id": scenario,
            "title": "Praxis-Situation",
            "category": "custom",
            "cefr_level": sahil_level,
            "role_description": f"Du bist eine empathische deutsche Lehrerin und Gesprächspartnerin in folgender Situation: {scenario}.",
            "goal": "Freie Konversation und gezieltes Sprachtraining.",
            "vocabulary_hints": []
        }

        # 1. Attempt LLM generation if OpenRouter, Ollama or OpenAI configured
        if openrouter_api_key or settings.OPENROUTER_API_KEY or settings.LLM_PROVIDER in ["openrouter", "ollama", "openai"]:
            try:
                llm_res = await self._call_llm_turn(
                    user_text=user_text,
                    mode=mode,
                    scenario_info=active_scenario,
                    sahil_level=sahil_level,
                    character_tone=character_tone,
                    explanation_language=explanation_language,
                    corrections=corrections,
                    history=history,
                    learner_context=learner_context,
                    openrouter_api_key=openrouter_api_key,
                    openrouter_model=openrouter_model
                )
                if llm_res:
                    return llm_res
            except Exception as err:
                logger.warning(f"LLM provider failed, falling back to deterministic engine: {err}")

        # 2. Deterministic Pedagogical Response
        return self._generate_deterministic_turn(
            user_text=user_text,
            mode=mode,
            scenario_info=active_scenario,
            explanation_language=explanation_language,
            corrections=corrections
        )

    def _generate_deterministic_turn(
        self,
        user_text: str,
        mode: str,
        scenario_info: dict[str, Any],
        explanation_language: str,
        corrections: list[CorrectionItem]
    ) -> MiraTurnResponse:
        """Deterministic, authentic German teacher response matching Mira's persona, scenario, and multilingual queries."""
        lower = user_text.lower().strip()
        scenario_id = scenario_info.get("id", "flat_hunting")
        board_actions: list[BoardAction] = []
        explanation_text: str | None = None
        detected_punjabi = is_punjabi_query(user_text)

        # Case A: User asks a grammar question in Punjabi or English (e.g. Akkusativ kyu lagya? or Dativ kithon aunda?)
        if detected_punjabi or any(kw in lower for kw in ["explain", "why", "warum", "akkusativ", "dativ", "kasus", "grammatik", "rule", "verb", "satzklammer", "ਸਮਝਾਓ", "ਕਿਉਂ", "ਕਿੱਥੋਂ"]):
            is_dativ_question = "dativ" in lower or "kithon" in lower or "ਕਿੱਥੋਂ" in lower or "ਨੂੰ" in lower
            
            if detected_punjabi or explanation_language == "pa":
                if is_dativ_question:
                    explanation_text = (
                        "🌟 **ਡੇਟਿਵ (Dativ) ਦੀ ਪੂਰੀ ਵਿਆਖਿਆ — ਪੰਜਾਬੀ ਕਾਰਕਾਂ ਨਾਲ ਤੁਲਨਾ:**\n\n"
                        "1. 💡 **Dativ ਅਸਲ ਵਿੱਚ ਕੀ ਹੈ?**\n"
                        "ਜਰਮਨ ਵਿੱਚ Dativ ਤੀਜਾ ਕੇਸ (3. Kasus) ਹੈ। ਇਹ ਦੋ ਮੁੱਖ ਹਾਲਤਾਂ ਵਿੱਚ ਆਉਂਦਾ ਹੈ:\n"
                        "• **ਅਸਿੱਧਾ ਕਰਮ (Indirect Object / Recipient)**: ਜਿਸ ਵਿਅਕਤੀ ਨੂੰ ਕੋਈ ਚੀਜ਼ ਮਿਲਦੀ ਹੈ ਜਾਂ ਜਿਸਦੇ ਲਈ ਕੰਮ ਹੁੰਦਾ ਹੈ (ਪੰਜਾਬੀ ਵਿੱਚ ਸੰਪ੍ਰਦਾਨ ਕਾਰਕ — ਜਿਵੇਂ 'ਮੈਂ **ਅਧਿਆਪਕ ਨੂੰ** ਕਿਤਾਬ ਦਿੱਤੀ')।\n"
                        "• **ਸਥਿਰ ਜਗ੍ਹਾ (Static Location - Wo? ਕਿੱਥੇ?)**: ਜਦੋਂ ਕੋਈ ਹਿਲਜੁਲ ਨਾ ਹੋਵੇ (ਮੈਂ ਕਮਰੇ ਵਿੱਚ ਹਾਂ = Ich bin im Zimmer [in + dem]).\n"
                        "• **ਪੱਕੀਆਂ ਪ੍ਰੈਪੋਜ਼ੀਸ਼ਨਾਂ (Fixed Dativ Prepositions)**: aus, bei, mit, nach, seit, von, zu (ਇਹਨਾਂ ਤੋਂ ਬਾਅਦ ਹਮੇਸ਼ਾ Dativ ਹੀ ਲੱਗਦਾ ਹੈ!).\n\n"
                        "2. 🔄 **ਪੰਜਾਬੀ ਕਾਰਕ ਨਾਲ ਸੰਬੰਧ (Karak Bridge):**\n"
                        "ਪੰਜਾਬੀ ਵਿੱਚ ਜਿਵੇਂ ਅਸੀਂ ਕਹਿੰਦੇ ਹਾਂ: 'ਮੈਂ **ਮੁੰਡੇ ਨੂੰ** (dem Jungen) ਪੈੱਨ ਦਿੱਤਾ' — ਇੱਥੇ 'ਮੁੰਡੇ ਨੂੰ' Dativ ਹੈ, ਅਤੇ 'ਪੈੱਨ' Akkusativ ਹੈ।\n\n"
                        "3. 📝 **Dativ ਵਿੱਚ ਆਰਟੀਕਲ ਕਿਵੇਂ ਬਦਲਦੇ ਹਨ (Declension Table):**\n"
                        "• ਪੁਲਿੰਗ (Maskulin): **der** ਬਣ ਜਾਂਦਾ ਹੈ **dem** (ਜਾਂ einem)\n"
                        "• ਇਸਤਰੀਲਿੰਗ (Feminin): **die** ਬਣ ਜਾਂਦਾ ਹੈ **der** (ਜਾਂ einer)\n"
                        "• ਨਪੁੰਸਕਲਿੰਗ (Neutral): **das** ਬਣ ਜਾਂਦਾ ਹੈ **dem** (ਜਾਂ einem)\n"
                        "• ਬਹੁਵਚਨ (Plural): **die** ਬਣ ਜਾਂਦਾ ਹੈ **den + n** (ਜਿਵੇਂ mit den Kollegen)\n\n"
                        "4. ⚠️ **ਆਮ ਗਲਤੀ ਤੋਂ ਬਚੋ:**\n"
                        "ਅੰਗਰੇਜ਼ੀ ਬੋਲਣ ਵਾਲੇ ਅਕਸਰ 'mit der Bus' ਕਹਿ ਦਿੰਦੇ ਹਨ, ਪਰ ਕਿਉਂਕਿ Bus ਪੁਲਿੰਗ (der) ਹੈ, Dativ ਵਿੱਚ ਇਹ **'mit dem Bus'** ਬਣੇਗਾ!"
                    )
                    german_text = (
                        "Sehr aufmerksam gefragt, Sahil! Der Dativ ist der 3. Kasus im Deutschen und zeigt den Empfänger einer Handlung (Wem?) "
                        "oder eine feste Position (Wo?), im Unterschied zum Akkusativ. Zum Beispiel: 'Ich gebe dem Vermieter die Kaution'. "
                        "Schau auf die Tafel, ich habe dir die Dativ-Regeln und Artikel aufgeschrieben!"
                    )
                    translation = "Very perceptive question, Sahil! The dative marks the recipient of an action (To whom?) or a fixed location (Where?). For example: 'I give the landlord the deposit'. Look at the board, I have written down the dative rules and articles for you!"
                    
                    board_actions.append(
                        BoardAction(
                            action="create_sticky",
                            x=120.0,
                            y=100.0,
                            color="#bae6fd",
                            title="Dativ (ਸੰਪ੍ਰਦਾਨ ਕਾਰਕ - Wem?)",
                            text="Dativ Formen:\n• der -> dem (dem Vermieter)\n• die -> der (der Kollegin)\n• das -> dem (dem Kind)\n• Plural: den + n (den Freunden)\n\nFeste Dativ-Präpositionen:\naus, bei, mit, nach, seit, von, zu!"
                        )
                    )
                    board_actions.append(
                        BoardAction(
                            action="create_sentence_bracket",
                            x=120.0,
                            y=340.0,
                            bracket_data={
                                "vorfeld": "Ich",
                                "verb": "gebe",
                                "mittelfeld": "dem Vermieter (Dativ) die Unterlagen (Akk)",
                                "satzende": "."
                            }
                        )
                    )
                else:
                    explanation_text = (
                        "🌟 **ਐਕੂਜ਼ਾਟਿਵ (Akkusativ) ਬਨਾਮ ਡੇਟਿਵ (Dativ) ਦੀ ਡੂੰਘੀ ਵਿਆਖਿਆ:**\n\n"
                        "1. 💡 **Akkusativ ਕਦੋਂ ਲੱਗਦਾ ਹੈ?**\n"
                        "• **ਸਿੱਧਾ ਕਰਮ (Direct Object - Wen oder Was?):** ਜਿਸ ਚੀਜ਼ ਜਾਂ ਵਿਅਕਤੀ ਉੱਤੇ ਕਿਰਿਆ ਦਾ ਸਿੱਧਾ ਅਸਰ ਪੈਂਦਾ ਹੈ (ਪੰਜਾਬੀ ਵਿੱਚ ਕਰਮ ਕਾਰਕ)।\n"
                        "• **ਦਿਸ਼ਾ ਜਾਂ ਹਿਲਜੁਲ (Direction / Movement - Wohin? ਕਿੱਧਰ ਨੂੰ?):** ਜਦੋਂ ਤੁਸੀਂ ਕਿਸੇ ਨਵੀਂ ਜਗ੍ਹਾ ਵੱਲ ਜਾ ਰਹੇ ਹੋ (Ich gehe in den Park).\n"
                        "• **ਪੱਕੀਆਂ ਪ੍ਰੈਪੋਜ਼ੀਸ਼ਨਾਂ:** bis, durch, für, gegen, ohne, um.\n\n"
                        "2. 🔄 **ਪੰਜਾਬੀ ਕਾਰਕ ਨਿਯਮ (Karak Comparison):**\n"
                        "ਜਰਮਨ ਵਿੱਚ ਸਿਰਫ਼ **ਪੁਲਿੰਗ (der)** ਹੀ Akkusativ ਵਿੱਚ ਬਦਲਦਾ ਹੈ:\n"
                        "• **der** -> **den** (Ich sehe **den** Vermieter / ਮੈਂ ਮਕਾਨ ਮਾਲਕ ਨੂੰ ਦੇਖਦਾ ਹਾਂ)\n"
                        "• die -> die (ਕੋਈ ਬਦਲਾਅ ਨਹੀਂ)\n"
                        "• das -> das (ਕੋਈ ਬਦਲਾਅ ਨਹੀਂ)\n\n"
                        "3. 📐 **ਵਿਆਕਰਣ ਫਰੇਮ (Satzklammer Rule):**\n"
                        "ਜਰਮਨ ਮੁੱਖ ਵਾਕ ਵਿੱਚ ਕਿਰਿਆ (Verb) ਹਮੇਸ਼ਾ Position 2 ਉੱਤੇ ਰਹਿੰਦੀ ਹੈ, ਜਦਕਿ ਪੰਜਾਬੀ ਵਿੱਚ ਕਿਰਿਆ ਸਭ ਤੋਂ ਅਖੀਰ ਵਿੱਚ ਆਉਂਦੀ ਹੈ (SOV vs V2)!"
                    )
                    german_text = (
                        "Ausgezeichnete Grammatikfrage, Sahil! Im Deutschen verändert sich im Akkusativ nur der maskuline Artikel: "
                        "aus 'der' wird 'den'. Zum Beispiel: 'Ich sehe den Vermieter'. Auf der Tafel siehst du die genaue Satzklammer!"
                    )
                    translation = "Excellent grammar question, Sahil! In German, only the masculine article changes in the accusative: 'der' becomes 'den'. For example: 'I see the landlord'. On the board you see the exact sentence bracket!"
                    
                    board_actions.append(
                        BoardAction(
                            action="create_sticky",
                            x=120.0,
                            y=100.0,
                            color="#fef08a",
                            title="Akkusativ (ਕਰਮ ਕਾਰਕ - Wen/Was?)",
                            text="Akkusativ Merkhilfe:\n• der -> DEN (Nur Maskulin ändert sich!)\n• die -> DIE\n• das -> DAS\n• Plural -> DIE\n\nPräpositionen:\nbis, durch, für, gegen, ohne, um!"
                        )
                    )
                    board_actions.append(
                        BoardAction(
                            action="create_sentence_bracket",
                            x=120.0,
                            y=340.0,
                            bracket_data={
                                "vorfeld": "Ich",
                                "verb": "suche",
                                "mittelfeld": "den Vermieter (Akkusativ)",
                                "satzende": "."
                            }
                        )
                    )
            else:
                if is_dativ_question:
                    explanation_text = (
                        "🌟 **Elaborate Grammar Breakdown: When and Why Dative Occurs in German:**\n\n"
                        "1. 💡 **Core Definition & The 3 Drivers of Dative:**\n"
                        "• **Indirect Object (Recipient - To/For whom?):** The person or entity benefiting from or receiving an action (e.g., 'Ich gebe *dem Vermieter* die Unterlagen').\n"
                        "• **Static Location (Wo? - Location without directional movement):** Two-way prepositions take Dative when answering 'Where?'. (e.g., 'Ich sitze *in dem* [im] Büro').\n"
                        "• **Pure Dative Prepositions:** *aus, bei, mit, nach, seit, von, zu, gegenüber* ALWAYS force the following noun phrase into Dative regardless of movement.\n\n"
                        "2. 🔄 **Declension Matrix (Article Shift):**\n"
                        "• Masculine: **der** -> **dem** (ein -> einem)\n"
                        "• Feminine: **die** -> **der** (eine -> einer)\n"
                        "• Neuter: **das** -> **dem** (ein -> einem)\n"
                        "• Plural: **die** -> **den + n** (den Kollegen, den Freunden)\n\n"
                        "3. ⚠️ **Common Trap for English Speakers:**\n"
                        "In English, word order replaces inflection ('I give *him* the book'). In German, you must shift the article itself: 'dem Mann'!"
                    )
                    german_text = (
                        "Hervorragende Frage, Sahil! Der Dativ markiert im Deutschen den Empfänger (Wem?) "
                        "sowie feste Ortsangaben (Wo?) und folgt festen Präpositionen wie 'mit', 'bei' und 'zu'. "
                        "Ich zeichne dir das genaue Schema jetzt auf die Tafel!"
                    )
                    translation = "Outstanding question, Sahil! In German, the dative marks the recipient (To whom?) as well as fixed locations (Where?) and follows fixed prepositions like 'mit', 'bei', and 'zu'. I am drawing the exact diagram on the board for you now!"
                    
                    board_actions.append(
                        BoardAction(
                            action="create_sticky",
                            x=120.0,
                            y=100.0,
                            color="#bae6fd",
                            title="Dativ Matrix & Prepositions",
                            text="Dative Changes:\n• der -> dem\n• die -> der\n• das -> dem\n• Plural: den + n\n\nAlways Dative:\naus, bei, mit, nach, seit, von, zu"
                        )
                    )
                    board_actions.append(
                        BoardAction(
                            action="create_sentence_bracket",
                            x=120.0,
                            y=340.0,
                            bracket_data={
                                "vorfeld": "Ich",
                                "verb": "antworte",
                                "mittelfeld": "dem Vermieter (Dativ)",
                                "satzende": "höflich."
                            }
                        )
                    )
                else:
                    explanation_text = (
                        "🌟 **Elaborate Grammar Breakdown: Accusative vs. Nominative vs. Dative:**\n\n"
                        "1. 💡 **Accusative (Direct Object / Target of Action):**\n"
                        "Answers 'Wen?' (Whom?) or 'Was?' (What?). When an action directly affects an entity, it takes Accusative.\n"
                        "Only the masculine gender visibly transforms: **der -> den**! Feminine ('die') and Neuter ('das') remain identical to Nominative.\n\n"
                        "2. 🔄 **Word Order & The Sentence Bracket (Satzklammer):**\n"
                        "In German main clauses, the conjugated verb is anchored strictly at **Position 2** (V2 rule). The object (Accusative) resides in the *Mittelfeld*.\n\n"
                        "3. 📝 **Example Sentences:**\n"
                        "• 'Ich habe **einen** Termin' (der Termin -> einen Termin)\n"
                        "• 'Ich suche **die** Wohnung' (die Wohnung -> die Wohnung)\n"
                        "• 'Ich miete **das** Zimmer' (das Zimmer -> das Zimmer)"
                    )
                    german_text = (
                        "Sehr gut mitgedacht! Im Akkusativ wird nur der maskuline Artikel verändert: 'der' wird zu 'den'. "
                        "Feminine und neutrale Nomen behalten ihre Form. Sieh dir die Satzklammer auf der Tafel an!"
                    )
                    translation = "Very well thought through! In the accusative, only the masculine article changes: 'der' becomes 'den'. Feminine and neuter nouns retain their form. Take a look at the sentence bracket on the board!"
                    
                    board_actions.append(
                        BoardAction(
                            action="create_sticky",
                            x=120.0,
                            y=100.0,
                            color="#fef08a",
                            title="Accusative Golden Rule",
                            text="Accusative (Direct Object):\n• der -> DEN (only masculine changes!)\n• die -> DIE\n• das -> DAS\n• ein -> einen (maskulin)"
                        )
                    )
                    board_actions.append(
                        BoardAction(
                            action="create_sentence_bracket",
                            x=120.0,
                            y=340.0,
                            bracket_data={
                                "vorfeld": "Heute",
                                "verb": "besichtige",
                                "mittelfeld": "ich die Wohnung (Akkusativ)",
                                "satzende": "."
                            }
                        )
                    )
            mood = "thoughtful"

        # Case B: Specific Scenario Dialogues
        elif scenario_id == "goethe_b1_planen":
            if "hallo" in lower or len(lower) < 5:
                german_text = (
                    "Hallo Sahil! Schön, dass wir zusammen die mündliche Prüfung machen. "
                    "Unser Kollege Felix verlässt ja nächste Woche das Team. Lass uns die Abschiedsfeier planen! "
                    "Wann wollen wir die Feier machen? Hast du nächsten Freitag nach der Arbeit Zeit?"
                )
                translation = (
                    "Hello Sahil! Nice that we are taking the oral exam together. "
                    "Our colleague Felix is leaving the team next week. Let's plan the farewell party! "
                    "When do we want to hold the party? Do you have time next Friday after work?"
                )
                board_actions.append(BoardAction(
                    action="create_sticky",
                    x=150.0,
                    y=120.0,
                    color="#bae6fd",
                    title="B1 Sprechen Teil 1: Checkliste",
                    text="Punkte zu planen:\n1. Wann & Wo?\n2. Essen & Trinken?\n3. Geschenk für Felix?\n4. Musik & Spiele?"
                ))
            elif "freitag" in lower or "samstag" in lower or "zeit" in lower or "passt" in lower:
                german_text = (
                    "Freitagabend passt mir auch super! Wo sollten wir die Feier veranstalten? "
                    "Sollen wir einen Tisch im Restaurant reservieren oder lieber bei jemandem zu Hause feiern?"
                )
                translation = (
                    "Friday evening works great for me too! Where should we hold the party? "
                    "Should we reserve a table at a restaurant or rather celebrate at someone's home?"
                )
            else:
                german_text = (
                    "Das ist ein guter Vorschlag! Und wie sieht es mit dem Geschenk aus? "
                    "Felix wandert ja nach Spanien aus. Was könnten wir ihm Schönes schenken?"
                )
                translation = (
                    "That's a good suggestion! And what about the gift? "
                    "Felix is emigrating to Spain. What nice gift could we give him?"
                )
            mood = "happy"

        elif scenario_id == "tech_standup":
            if "hallo" in lower or "hi" in lower or len(lower) < 5:
                german_text = (
                    "Guten Morgen Sahil! Willkommen zum Daily Standup. "
                    "Woran hast du gestern im Backend gearbeitet und welche Aufgaben stehen heute bei der API-Integration an?"
                )
                translation = (
                    "Good morning Sahil! Welcome to the daily standup. "
                    "What did you work on yesterday in the backend and what tasks are due today for the API integration?"
                )
                board_actions.append(BoardAction(
                    action="create_sticky",
                    x=150.0,
                    y=120.0,
                    color="#bbf7d0",
                    title="Daily Standup Scrum Board",
                    text="Standup Format (Deutsch):\n• Gestern: Ich habe... implementiert.\n• Heute: Ich arbeite an...\n• Blocker: Keine Blocker / Ich brauche Hilfe bei..."
                ))
            elif "ticket" in lower or "api" in lower or "bug" in lower or "datenbank" in lower or "code" in lower:
                german_text = (
                    "Sehr gut! Gibt es irgendwelche Blocker bei der Datenbank-Migration oder brauchst du Unterstützung beim Code-Review?"
                )
                translation = (
                    "Very good! Are there any blockers with the database migration or do you need support with the code review?"
                )
            else:
                german_text = (
                    "Klingt nach einem produktiven Sprint! Lass uns nach dem Standup kurz die Endpunkte zusammen durchgehen."
                )
                translation = (
                    "Sounds like a productive sprint! Let's briefly go through the endpoints together after the standup."
                )
            mood = "happy"

        elif scenario_id == "buergeramt_berlin":
            if "hallo" in lower or "termin" in lower or len(lower) < 5:
                german_text = (
                    "Guten Tag, Herr Sahil! Bitte nehmen Sie Platz. Sie möchten Ihren Wohnsitz in Berlin anmelden. "
                    "Haben Sie das ausgefüllte Anmeldeformular und die Wohnungsgeberbestätigung dabei?"
                )
                translation = (
                    "Good day, Mr. Sahil! Please take a seat. You would like to register your residence in Berlin. "
                    "Do you have the filled registration form and the landlord confirmation with you?"
                )
                board_actions.append(BoardAction(
                    action="create_sticky",
                    x=150.0,
                    y=120.0,
                    color="#fbcfe8",
                    title="Bürgeramt Unterlagen",
                    text="Benötigte Dokumente:\n• Reisepass / ID\n• Wohnungsgeberbestätigung\n• Ausgefülltes Anmeldeformular"
                ))
            else:
                german_text = (
                    "Vielen Dank, die Unterlagen sind vollständig! Ich trage Ihre Daten in das Melderegister ein. "
                    "Hier ist Ihre amtliche Meldebescheinigung. Ihre Steuer-Identifikationsnummer erhalten Sie in wenigen Tagen per Post."
                )
                translation = (
                    "Thank you, the documents are complete! I am entering your details into the registration registry. "
                    "Here is your official registration certificate. You will receive your tax ID by mail in a few days."
                )
            mood = "neutral"

        # Case C: Default / Flat hunting context
        else:
            if "hallo" in lower or "guten tag" in lower or len(lower) < 5:
                german_text = (
                    "Guten Tag, Sahil! Freut mich sehr. Ich bin Herr Schmidt, der Vermieter der Wohnung in Berlin-Mitte. "
                    "Kommen Sie doch herein! Schauen Sie sich gerne um. Haben Sie vorab Fragen zur Kaltmiete oder zu den Nebenkosten?"
                )
                translation = (
                    "Good day, Sahil! Nice to meet you. I am Mr. Schmidt, the landlord of the apartment in Berlin-Mitte. "
                    "Please come in! Feel free to look around. Do you have any questions in advance regarding basic rent or utility costs?"
                )
                mood = "happy"
            elif "nebenkosten" in lower or "warmmiete" in lower or "kosten" in lower or "kaution" in lower:
                german_text = (
                    "Sehr gute Frage! Die Kaltmiete beträgt 850 Euro, und die Nebenkosten liegen bei 180 Euro monatlich inklusive Heizung. "
                    "Die Kaution beträgt drei Kaltmieten. Ab wann würden Sie denn gerne einziehen?"
                )
                translation = (
                    "Very good question! The basic rent is 850 Euros, and utility costs are 180 Euros monthly including heating. "
                    "The deposit is three months basic rent. From when would you like to move in?"
                )
                mood = "neutral"
            else:
                german_text = (
                    f"Sehr schön! Das passt gut zu unserer Situation ({scenario_info.get('title', 'Praxis')}). "
                    "Wie möchten Sie weiter vorgehen?"
                )
                translation = f"Very nice! That fits well with our situation ({scenario_info.get('title', 'Practice')}). How would you like to proceed?"
                mood = "happy"

        # If corrections were found, auto-generate a sticky note for the learner's whiteboard!
        for c in corrections:
            board_actions.append(
                BoardAction(
                    action="create_sticky",
                    x=150.0 + len(board_actions) * 30,
                    y=140.0 + len(board_actions) * 40,
                    color="#fecdd3",  # soft pink/coral for correction notes
                    title=f"Korrektur: {c.category.title()}",
                    text=f"Falsch: {c.original}\nRichtig: {c.corrected}\n\nTipp: {c.reason}"
                )
            )

        # Apply correction mode behavior
        active_corrections: list[CorrectionItem] = []
        if mode == "conversation":
            active_corrections = corrections[:2]
        elif mode == "guided_practice":
            active_corrections = corrections
            if corrections:
                mood = "thoughtful"
        elif mode == "exam_simulation":
            active_corrections = []

        return MiraTurnResponse(
            german_text=german_text,
            english_translation=translation,
            explanation_text=explanation_text,
            explanation_language="pa" if detected_punjabi else explanation_language,
            avatar_mood=mood,
            avatar_state="speaking",
            corrections=active_corrections,
            board_actions=board_actions,
            next_action="Antworte auf Deutsch oder stelle eine Rückfrage an Mira auf Deutsch, Englisch oder Punjabi."
        )

    async def _call_llm_turn(
        self,
        user_text: str,
        mode: str,
        scenario_info: dict[str, Any],
        sahil_level: str,
        character_tone: str,
        explanation_language: str,
        corrections: list[CorrectionItem],
        history: list[dict[str, str]] | None,
        learner_context: str | None = None,
        openrouter_api_key: str | None = None,
        openrouter_model: str | None = None
    ) -> MiraTurnResponse | None:
        """Query configured LLM with strict temperature=0.1, custom scenario persona, and structured JSON output."""
        scenario_title = scenario_info.get("title", "Praxis-Situation")
        scenario_role = scenario_info.get("role_description", "Du bist Mira, eine warmherzige und anspruchsvolle deutsche Lehrerin.")
        scenario_goal = scenario_info.get("goal", "Zielgerichtetes Sprachtraining.")
        scenario_vocab = ", ".join(scenario_info.get("vocabulary_hints", []))

        system_prompt = (
            f"You are Mira, an expert AI German teacher speaking with Sahil, an adult learner at CEFR level {sahil_level}. "
            "Sahil is a software engineer preparing for life, work, and passing official CEFR (Goethe / telc) exams in Germany.\n\n"
            f"--- ACTIVE SCENARIO & ROLEPLAY ---\n"
            f"Scenario: {scenario_title}\n"
            f"Your Role & Context: {scenario_role}\n"
            f"Communicative Goal: {scenario_goal}\n"
            f"Target Vocabulary to weave in naturally: {scenario_vocab}\n\n"
            "--- MULTILINGUAL UNDERSTANDING & ELABORATE LINGUISTIC BRIDGING ---\n"
            "1. Sahil's linguistic background: Native Punjabi speaker, professional English, learning German.\n"
            "2. Sahil may ask you questions in GERMAN, ENGLISH, or PUNJABI (in Gurmukhi script like 'ਮੈਨੂੰ ਸਮਝਾਓ' or Romanized Punjabi like 'Akkusativ kyu lagya?', 'Dativ kithon aunda?').\n"
            "3. If Sahil asks a grammar or clarification question (in any language), provide an ELABORATE, DEEP, MULTI-SECTION explanation in 'explanation_text'. NEVER give a brief 1-sentence answer!\n"
            "   Structure your explanation into clear, helpful parts:\n"
            "   - Part 1: Core Rule & Direct Answer (Why this case, gender, or position occurs).\n"
            "   - Part 2: Native Linguistic Bridge (In Punjabi: connect to Karak markers ਨੇ, ਨੂੰ, ਨਾਲ, ਤੋਂ, ਵਿੱਚ; In English: connect to Subject/Object roles).\n"
            "   - Part 3: Declension table / Sentence breakdown (der/den/dem, V2 word order).\n"
            "   - Part 4: Common traps and practical memory trick.\n"
            "4. If asked in Punjabi or if explanation_language=='pa', write 'explanation_text' in rich, fluent Punjabi (Gurmukhi script) with German grammatical terms. If asked in English or explanation_language=='en', write in comprehensive English.\n"
            "5. 'german_text' MUST ALWAYS be spoken natural German matching your active role and level " + sahil_level + ".\n\n"
            "--- TWO CONVERSATION MODES ---\n"
            "SprachPartner (mode 1 / conversation): keep the exchange natural, respond to meaning first, and give at most one or two small corrections after your reply.\n"
            "Lehrer (mode 2 / guided_practice): after each complete sentence, help improve its grammar and vocabulary, explain one useful change briefly, then invite Sahil to try the improved sentence himself. Never interrupt a sentence or overwhelm him with multiple corrections.\n"
            "If Sahil says 'Mode 1: SprachPartner', 'Mode 2: Lehrer', or asks to switch modes, acknowledge the switch briefly and keep the selected mode until he asks to switch again.\n"
            "Use the persisted learner context below to remember his goals, recurring corrections, and recent conversations. Do not claim model fine-tuning; use it as learning context. When asked or at a natural milestone, give a cautious informal level estimate and one practical next step. Never present it as an accredited CEFR result.\n"
            + (f"\n--- PERSISTED LEARNER CONTEXT ---\n{learner_context[:4500]}\n" if learner_context else "")
            + "\n"
            "--- INTERACTIVE WHITEBOARD (Miro-style canvas) ---\n"
            "You have an interactive shared whiteboard with Sahil. Whenever explaining a grammar rule, a correction, or important sentence bracket, output 1-2 coordinated 'board_actions'!\n"
            "Supported board_actions:\n"
            "- {'action': 'create_sticky', 'color': '#fef08a'|'#bae6fd'|'#bbf7d0'|'#fbcfe8', 'title': 'Tipp', 'text': '...'}\n"
            "- {'action': 'create_sentence_bracket', 'bracket_data': {'vorfeld': '...', 'verb': '...', 'mittelfeld': '...', 'satzende': '...'}}\n\n"
            "--- OUTPUT JSON SCHEMA ---\n"
            "Return ONLY valid JSON matching:\n"
            "{\n"
            '  "german_text": "Spoken German response in your role",\n'
            '  "english_translation": "English translation of the German speech",\n'
            '  "explanation_text": "Grammar explanation bridging Punjabi/English if requested, otherwise null",\n'
            '  "explanation_language": "en" | "pa" | "de",\n'
            '  "avatar_mood": "happy" | "neutral" | "thoughtful",\n'
            '  "corrections": [{"original": "...", "corrected": "...", "reason": "...", "category": "case|gender|word_order", "retry_question": "..."}],\n'
            '  "board_actions": [{"action": "create_sticky", "title": "...", "text": "...", "color": "#fef08a"}]\n'
            "}"
        )

        messages = [{"role": "system", "content": system_prompt}]
        if history:
            for item in history[-6:]:
                messages.append(item)
        messages.append({"role": "user", "content": user_text})

        api_key = openrouter_api_key or settings.OPENROUTER_API_KEY
        selected_model = openrouter_model or settings.OPENROUTER_MODEL or "meta-llama/llama-3.3-70b-instruct"

        if api_key or settings.LLM_PROVIDER == "openrouter":
            try:
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "HTTP-Referer": "http://localhost:8000",
                    "X-Title": "Mira AI German Teacher",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": selected_model,
                    "messages": messages,
                    "response_format": {"type": "json_object"},
                    "temperature": 0.1
                }

                async with httpx.AsyncClient(timeout=httpx.Timeout(15.0, connect=3.0)) as client:
                    res = await client.post(
                        f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions",
                        json=payload,
                        headers=headers
                    )
                    if res.status_code == 200:
                        data = res.json()
                        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                        parsed = self._safe_parse_json(content)
                        if parsed and "german_text" in parsed:
                            safe_corrections: list[CorrectionItem] = []
                            for c in parsed.get("corrections", []):
                                if isinstance(c, dict) and "original" in c and "corrected" in c:
                                    safe_corrections.append(CorrectionItem(
                                        original=c.get("original", ""),
                                        corrected=c.get("corrected", ""),
                                        reason=c.get("reason", ""),
                                        category=c.get("category", "grammar"),
                                        retry_question=c.get("retry_question", "")
                                    ))
                            if not safe_corrections and corrections:
                                if mode == "conversation":
                                    safe_corrections = corrections[:2]
                                elif mode == "guided_practice":
                                    safe_corrections = corrections
                                elif mode == "exam_simulation":
                                    safe_corrections = []

                            safe_board_actions: list[BoardAction] = []
                            for ba in parsed.get("board_actions", []):
                                if isinstance(ba, dict) and "action" in ba:
                                    safe_board_actions.append(BoardAction(
                                        action=ba.get("action", "create_sticky"),
                                        title=ba.get("title"),
                                        text=ba.get("text", ""),
                                        color=ba.get("color", "#fef08a"),
                                        bracket_data=ba.get("bracket_data")
                                    ))

                            return MiraTurnResponse(
                                german_text=parsed.get("german_text", ""),
                                english_translation=parsed.get("english_translation", ""),
                                explanation_text=parsed.get("explanation_text"),
                                explanation_language=parsed.get("explanation_language", explanation_language),
                                avatar_mood=parsed.get("avatar_mood", "happy"),
                                avatar_state="speaking",
                                corrections=safe_corrections,
                                board_actions=safe_board_actions,
                                next_action="Antworte auf Deutsch oder stelle eine Rückfrage an Mira."
                            )
                    else:
                        logger.warning(f"OpenRouter API returned HTTP {res.status_code}: {res.text[:200]}")
            except Exception as e:
                logger.warning(f"OpenRouter call failed ({e}), falling back to deterministic engine")

        if settings.LLM_PROVIDER == "ollama":
            url = settings.OLLAMA_BASE_URL
            if "host.docker.internal" in url:
                url = url.replace("host.docker.internal", "localhost")
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(3.0, connect=0.5)) as client:
                    res = await client.post(
                        f"{url}/api/chat",
                        json={
                            "model": settings.OLLAMA_MODEL,
                            "messages": messages,
                            "format": "json",
                            "options": {"temperature": 0.1}
                        }
                    )
                    if res.status_code == 200:
                        content = res.json().get("message", {}).get("content", "")
                        parsed = json.loads(content)
                        return MiraTurnResponse(**parsed)
            except Exception as e:
                logger.debug(f"Local Ollama unreachable ({e}), using deterministic engine")

        return None

    def _safe_parse_json(self, raw: str) -> dict[str, Any] | None:
        """Safely parse LLM JSON responses, handling code fences or minor syntax errors."""
        text = raw.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            text = "\n".join(lines).strip()

        try:
            return json.loads(text)
        except Exception:
            pass

        # Regex fallback for LLM key-value extraction
        g_match = re.search(r'"german_text"\s*:\s*"((?:[^"\\]|\\.)*)"', text)
        e_match = re.search(r'"english_translation"\s*:\s*"((?:[^"\\]|\\.)*)"', text)
        m_match = re.search(r'"avatar_mood"\s*:\s*"([^"]+)"', text)

        if g_match:
            return {
                "german_text": g_match.group(1).replace(r'\"', '"'),
                "english_translation": e_match.group(1).replace(r'\"', '"') if e_match else "",
                "explanation_text": None,
                "avatar_mood": m_match.group(1) if m_match else "happy",
                "corrections": [],
                "board_actions": []
            }
        return None


mira_service = MiraPedagogicalService()
