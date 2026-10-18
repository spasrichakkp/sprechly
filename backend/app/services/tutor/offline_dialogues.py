"""Mira's offline dialogues per scenario (used when no model is available).

Each scenario has one function that picks a reply from the learner's words; the table
``SCENARIO_DIALOGUES`` selects it, and every other scenario uses the flat-hunting one.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from app.schemas.tutor import BoardAction
from app.services.learner.identity import LearnerIdentity


@dataclass(frozen=True)
class DialogueReply:
    german_text: str
    translation: str
    mood: str
    board_actions: tuple[BoardAction, ...] = ()


Dialogue = Callable[[str, LearnerIdentity, Mapping[str, Any]], DialogueReply]


def planning_partner(lower: str, learner: LearnerIdentity, scenario_info: Mapping[str, Any]) -> DialogueReply:
    """Goethe B1 Teil 1 practice: planning Felix's farewell party."""
    board_actions: list[BoardAction] = []
    if "hallo" in lower or len(lower) < 5:
        german_text = (
            f"Hallo {learner.name}! Schön, dass wir zusammen die mündliche Prüfung machen. "
            "Unser Kollege Felix verlässt ja nächste Woche das Team. Lass uns die Abschiedsfeier planen! "
            "Wann wollen wir die Feier machen? Hast du nächsten Freitag nach der Arbeit Zeit?"
        )
        translation = (
            f"Hello {learner.name}! Nice that we are taking the oral exam together. "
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
    return DialogueReply(german_text, translation, mood, tuple(board_actions))


def tech_standup(lower: str, learner: LearnerIdentity, scenario_info: Mapping[str, Any]) -> DialogueReply:
    """Daily stand-up in a Berlin software team."""
    board_actions: list[BoardAction] = []
    if "hallo" in lower or "hi" in lower or len(lower) < 5:
        german_text = (
            f"Guten Morgen {learner.name}! Willkommen zum Daily Standup. "
            "Woran hast du gestern im Backend gearbeitet und welche Aufgaben stehen heute bei der API-Integration an?"
        )
        translation = (
            f"Good morning {learner.name}! Welcome to the daily standup. "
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
    return DialogueReply(german_text, translation, mood, tuple(board_actions))


def buergeramt(lower: str, learner: LearnerIdentity, scenario_info: Mapping[str, Any]) -> DialogueReply:
    """Registering an address at the Bürgeramt (formal Sie)."""
    board_actions: list[BoardAction] = []
    if "hallo" in lower or "termin" in lower or len(lower) < 5:
        german_text = (
            f"Guten Tag, {learner.name}! Bitte nehmen Sie Platz. Sie möchten Ihren Wohnsitz in Berlin anmelden. "
            "Haben Sie das ausgefüllte Anmeldeformular und die Wohnungsgeberbestätigung dabei?"
        )
        translation = (
            f"Good day, {learner.name}! Please take a seat. You would like to register your residence in Berlin. "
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
    return DialogueReply(german_text, translation, mood, tuple(board_actions))


def flat_hunting(lower: str, learner: LearnerIdentity, scenario_info: Mapping[str, Any]) -> DialogueReply:
    """Default: the landlord Herr Schmidt shows a flat in Berlin-Mitte."""
    board_actions: list[BoardAction] = []
    if "hallo" in lower or "guten tag" in lower or len(lower) < 5:
        german_text = (
            f"Guten Tag, {learner.name}! Freut mich sehr. Ich bin Herr Schmidt, der Vermieter der Wohnung in Berlin-Mitte. "
            "Kommen Sie doch herein! Schauen Sie sich gerne um. Haben Sie vorab Fragen zur Kaltmiete oder zu den Nebenkosten?"
        )
        translation = (
            f"Good day, {learner.name}! Nice to meet you. I am Mr. Schmidt, the landlord of the apartment in Berlin-Mitte. "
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
    return DialogueReply(german_text, translation, mood, tuple(board_actions))


SCENARIO_DIALOGUES: Mapping[str, Dialogue] = MappingProxyType(
    {
        "goethe_b1_planen": planning_partner,
        "tech_standup": tech_standup,
        "buergeramt_berlin": buergeramt,
    }
)


def scenario_reply(lower: str, learner: LearnerIdentity, scenario_info: Mapping[str, Any]) -> DialogueReply:
    dialogue = SCENARIO_DIALOGUES.get(scenario_info.get("id", "flat_hunting"), flat_hunting)
    return dialogue(lower, learner, scenario_info)
