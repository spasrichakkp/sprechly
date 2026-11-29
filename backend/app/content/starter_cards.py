"""The three review cards (Berlin flat hunting) every new account starts with; a reset of the
learning state adds them again."""

from app.core.immutable import freeze

STARTER_CARDS = freeze([
    {"word": "die Warmmiete", "translation": "rent including heating/utilities",
     "example": "Wie hoch ist die Warmmiete monatlich?"},
    {"word": "die Kaltmiete", "translation": "basic rent excluding heating",
     "example": "Die Kaltmiete beträgt 850 Euro."},
    {"word": "die Kaution", "translation": "security deposit (usually 3 cold rents)",
     "example": "Die Kaution muss vor der Schlüsselübergabe überwiesen werden."},
])
