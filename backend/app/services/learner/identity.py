"""The learner's name and native language (Settings → Lernprofil).

Both live on the ``User`` row (``display_name``, ``native_language``) and are read by
every prompt that talks to or about the learner: typed turns, live calls (Pipecat,
LiveKit), exam practice and the exam evaluation. The learner's gender is not known,
so prompts use the name or "they", never "he"/"she".

Explanation languages are English, German and the learner's native language; the
choice is stored in ``MiraTeacherConfig.explanation_language``.
"""

import re
from dataclasses import dataclass

from app.content.languages import (
    GERMAN,
    NATIVE_LANGUAGES,
    ROMANIZED_PUNJABI_MARKERS,
    NativeLanguage,
)
from app.models.user import User

# The seeded profile (see ``get_or_create_learner``); both are changed in Settings.
DEFAULT_LEARNER_NAME = "Sahil"


DEFAULT_NATIVE_LANGUAGE = "pa"


MAX_NAME_LENGTH = 40


def native_language(code: str | None) -> NativeLanguage:
    """The language for a stored code; unknown codes (older rows) keep a readable name."""
    if code in NATIVE_LANGUAGES:
        return NATIVE_LANGUAGES[code]
    if code == GERMAN.code:
        return GERMAN
    label = (code or DEFAULT_NATIVE_LANGUAGE).strip() or DEFAULT_NATIVE_LANGUAGE
    return NATIVE_LANGUAGES.get(label) or NativeLanguage(label, label, label, label)


def language_name(code: str | None) -> str:
    """English name for prompts ("en" → "English", "pa" → "Punjabi")."""
    return native_language(code).name_en


def normalize_display_name(value: str) -> str:
    """Trimmed name with single spaces; empty or over-long names are rejected."""
    name = re.sub(r"\s+", " ", value or "").strip()
    if not name:
        raise ValueError("Bitte gib einen Namen ein.")
    if len(name) > MAX_NAME_LENGTH:
        raise ValueError(f"Der Name darf höchstens {MAX_NAME_LENGTH} Zeichen lang sein.")
    if any(ch in name for ch in "<>{}[]\\"):
        raise ValueError("Der Name darf keine Sonderzeichen wie < > { } [ ] enthalten.")
    return name


def explanation_language_codes(native_code: str) -> list[str]:
    """English, the native language (when it is neither English nor German), German."""
    codes = ["en"]
    if native_code not in {"en", "de"}:
        codes.append(native_code)
    codes.append("de")
    return codes


@dataclass(frozen=True)
class LearnerIdentity:
    name: str = DEFAULT_LEARNER_NAME
    native_language: str = DEFAULT_NATIVE_LANGUAGE

    @property
    def language(self) -> NativeLanguage:
        return native_language(self.native_language)

    def prompt_line(self) -> str:
        """One line for every system prompt: who the learner is."""
        language = self.language
        endonym = f" ({language.endonym})" if language.endonym != language.name_en else ""
        return (
            f"The learner's name is {self.name}. Their native language is {language.name_en}{endonym}. "
            f"Address them as {self.name} (with 'du'); their gender is unknown, so never assume one: "
            f"when a role needs the formal 'Sie', greet them with the full name (\"Guten Tag, {self.name}\"), "
            "never with Herr or Frau."
        )

    def bridge_guidance(self) -> str:
        """How explanations may link German grammar to the learner's native language."""
        language = self.language
        if language.code in {"en", "de"}:
            return "In English: connect cases to subject, object and recipient roles."
        bridge = language.bridge or (
            f"compare with how {language.name_en} marks subject, object, recipient and place "
            "(case endings, particles, postpositions or word order)"
        )
        return f"In {language.name_en}: {bridge}. In English: connect to subject/object roles."

    def asks_in_native_language(self, text: str) -> bool:
        """True when a message is written in the learner's native language (script or romanized Punjabi)."""
        language = self.language
        if language.script and re.search(language.script, text):
            return True
        if language.code == "pa":
            lower = text.lower()
            return any(marker in lower for marker in ROMANIZED_PUNJABI_MARKERS)
        return False


def learner_identity(user: User | None) -> LearnerIdentity:
    if user is None:
        return LearnerIdentity()
    return LearnerIdentity(
        name=(getattr(user, "display_name", None) or "").strip() or DEFAULT_LEARNER_NAME,
        native_language=getattr(user, "native_language", None) or DEFAULT_NATIVE_LANGUAGE,
    )


def personalize(text: str, learner: LearnerIdentity) -> str:
    """Fill the ``{learner}`` placeholder of scenario role texts with the learner's name.

    A plain replacement, not ``str.format``: custom scenario texts are typed by the
    learner and may contain other braces.
    """
    return text.replace("{learner}", learner.name)
