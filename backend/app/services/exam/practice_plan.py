"""The learner's next practice steps after an evaluated round."""

from app.models.mira import ExamLevel
from app.schemas.exam import ExamEvaluationRequest, ExamEvaluationResponse
from app.services.exam.topics import is_telc_b2


def build_next_session_plan(
    req: ExamEvaluationRequest, evaluation: ExamEvaluationResponse
) -> list[str]:
    """Create a short, evidence-based practice sequence from this attempt."""
    plan = [
        "Deutschstart: Nenne drei deutsche Stichwörter zum Thema und bilde daraus fünf kurze, zusammenhängende Sätze. Baue lieber klare Einzelsätze als einen langen Satz."
    ]

    if evaluation.corrections:
        correction = evaluation.corrections[0]
        plan.append(
            f"Zielformulierung wiederverwenden: Übe „{correction.corrected_example}“ zuerst ohne Vorlage und bilde danach zwei eigene Sätze mit derselben Struktur."
        )
    observations = evaluation.delivery_observations
    has_fillers = bool(observations and observations.fillers)
    has_english = bool(observations and observations.english_code_switches)
    if has_fillers and has_english:
        plan.append(
            "Wenn du kurz nachdenken musst, sage „Lass mich kurz überlegen“. Bei einem englischen Ausdruck finde zwei deutsche Stichwörter und formuliere damit weiter."
        )
    elif has_fillers:
        plan.append(
            "Wenn du kurz nachdenken musst, sage einmal „Lass mich kurz überlegen“ und setze deinen Gedanken anschließend auf Deutsch fort."
        )
    elif has_english:
        plan.append(
            "Wenn dir ein englischer Ausdruck herausrutscht, halte kurz inne, finde zwei deutsche Stichwörter und formuliere den Gedanken mit ihnen neu."
        )

    skill_gap = next(
        (
            skill
            for status in ("used_with_errors", "not_shown")
            for skill in evaluation.level_skills
            if skill.status == status and skill.area == "grammar"
        ),
        None,
    )
    if skill_gap:
        plan.append(
            f"{req.exam_level.value}-Struktur üben: {skill_gap.skill}. Bilde drei eigene Sätze zum Thema "
            "und baue die Struktur in der nächsten Runde mindestens einmal ein."
        )

    steps = _TELC_B2_PRACTICE_STEP if is_telc_b2(req.exam_level, req.teil, req.topic_title) else _TEIL_PRACTICE_STEP[req.exam_level]
    plan.append(steps.get(req.teil, steps[1]))
    return plan


# B2 in the standard telc oral format (the topic decides the format)
_TELC_B2_PRACTICE_STEP: dict[int, str] = {
    1: "Übe Teil 1 erneut: ca. zwei Minuten zusammenhängend über eine Erfahrung (Ablauf, Bedeutung, Bewertung), dann Miras Rückfragen beantworten und ihr nach ihrem Vortrag selbst ein bis zwei Rückfragen stellen.",
    2: "Übe Teil 2 erneut: den Kern des Textes kurz zusammenfassen, deine Position mit Argument und Beispiel nennen, direkt auf Miras Gegenargument eingehen und mit einem differenzierten Fazit schließen.",
    3: "Übe Teil 3 erneut: zu jedem Verhandlungspunkt einen Vorschlag machen, Alternativen abwägen, einen Kompromiss finden und am Ende die Aufgabenverteilung festhalten.",
}

_TEIL_PRACTICE_STEP: dict[ExamLevel, dict[int, str]] = {
    ExamLevel.B1: {
        1: "Prüfe Teil 1 erneut drei Minuten lang: Stell dich der Reihe nach vor (Name, Herkunft, Wohnen, Familie …), nenne einen Grund oder ein Beispiel und beantworte danach eine überraschende, aber faire Rückfrage.",
        2: "Prüfe Teil 2 sechs Minuten lang: Erzähl, was die Person auf deiner Karte meint, dann sprich über deine Erfahrungen und begründe deine Meinung mit einem Beispiel und einer Rückfrage an Mira.",
        3: "Prüfe Teil 3 sechs Minuten lang: Mach Vorschläge, reagiere auf eine realistische Einschränkung, finde einen Kompromiss und bestätige am Ende den gemeinsamen Plan.",
    },
    ExamLevel.B2: {
        1: "Übe Teil 1 erneut: zwei Minuten zu einem der acht Themen (Einleitung, die Stichpunkte, Schluss), dann zwei Prüferfragen beantworten und zum Schluss einen Aspekt aus Miras Kurzpräsentation in einer halben Minute erläutern.",
        2: "Übe Teil 2 drei Minuten lang: eröffne mit deinem Input, reagiere auf Miras Antwort, frag nach und geh auf ihren Input ein – locker, mit du.",
        3: "Übe Teil 3 noch einmal: zu jedem Stichpunkt einen Vorschlag machen, auf Miras Vorschläge mit Begründung reagieren, einen eigenen Punkt („…“) ergänzen und am Ende den gemeinsamen Plan festhalten.",
    },
}
