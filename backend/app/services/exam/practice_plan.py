"""The learner's next practice steps after an evaluated round."""

from app.models.mira import ExamLevel
from app.schemas.exam import ExamEvaluationRequest, ExamEvaluationResponse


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

    plan.append(_TEIL_PRACTICE_STEP[req.exam_level].get(req.teil, _TEIL_PRACTICE_STEP[req.exam_level][1]))
    return plan


_TEIL_PRACTICE_STEP: dict[ExamLevel, dict[int, str]] = {
    ExamLevel.B1: {
        1: "Prüfe Teil 1 erneut zwei Minuten frei: Stelle dich vor, nenne einen Grund oder ein Beispiel und beantworte danach eine überraschende, aber faire Rückfrage.",
        2: "Prüfe Teil 2 mit 30 Sekunden Vorbereitung und drei Minuten freiem Sprechen: Meinung, Grund, Beispiel und eine Rückfrage an Mira.",
        3: "Prüfe Teil 3 sechs Minuten lang: Mach Vorschläge, reagiere auf eine realistische Einschränkung, finde einen Kompromiss und bestätige am Ende den gemeinsamen Plan.",
    },
    ExamLevel.B2: {
        1: "Übe Teil 1 erneut: zwei Minuten zu einem der acht Themen (Einleitung, die Stichpunkte, Schluss), dann zwei Prüferfragen beantworten und zum Schluss einen Aspekt aus Miras Kurzpräsentation in einer halben Minute erläutern.",
        2: "Übe Teil 2 drei Minuten lang: eröffne mit deinem Input, reagiere auf Miras Antwort, frag nach und geh auf ihren Input ein – locker, mit du.",
        3: "Übe Teil 3 noch einmal: zu jedem Stichpunkt einen Vorschlag machen, auf Miras Vorschläge mit Begründung reagieren, einen eigenen Punkt („…“) ergänzen und am Ende den gemeinsamen Plan festhalten.",
    },
}
