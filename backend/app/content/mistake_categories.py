"""German names of mistake categories, as the learner sees them."""

from collections.abc import Mapping
from types import MappingProxyType

CATEGORY_LABELS: Mapping[str, str] = MappingProxyType(
    {
        "case": "Kasus",
        "gender": "Genus",
        "word_order": "Satzstellung",
        "vocabulary": "Wortschatz",
        "preposition": "Präpositionen",
        "fluency": "Sprechfluss",
        "verb_form": "Verbformen",
        "spelling": "Schreibung",
        "adjective_ending": "Adjektivendungen",
        "plural": "Pluralformen",
        "auxiliary": "haben/sein im Perfekt",
        "separable_verb": "trennbare Verben",
        "negation": "Verneinung",
        "clause_structure": "Satzbau",
    }
)
