"""Native languages Mira supports (Settings → Muttersprache) and words that identify them."""

from collections.abc import Mapping
from dataclasses import dataclass

from app.core.immutable import freeze


@dataclass(frozen=True)
class NativeLanguage:
    code: str
    name_en: str
    name_de: str
    endonym: str
    # Characters of the language's own script; None for Latin-script languages.
    script: str | None = None
    # How Mira links German grammar to this language in explanations.
    bridge: str | None = None


_LANGUAGES = (
    NativeLanguage("en", "English", "Englisch", "English",
                   bridge="connect cases to subject, direct object and indirect object roles"),
    NativeLanguage("pa", "Punjabi", "Punjabi", "ਪੰਜਾਬੀ", r"[਀-੿]",
                   "connect cases to the Karak markers ਨੇ, ਨੂੰ, ਨਾਲ, ਤੋਂ, ਵਿੱਚ"),
    NativeLanguage("hi", "Hindi", "Hindi", "हिन्दी", r"[ऀ-ॿ]",
                   "connect cases to the कारक postpositions ने, को, से, में, पर"),
    NativeLanguage("ur", "Urdu", "Urdu", "اردو", r"[؀-ۿ]",
                   "connect cases to the postpositions نے، کو، سے، میں"),
    NativeLanguage("bn", "Bengali", "Bengalisch", "বাংলা", r"[ঀ-৿]",
                   "connect cases to Bengali case endings and postpositions (-কে, -র, -এ)"),
    NativeLanguage("gu", "Gujarati", "Gujarati", "ગુજરાતી", r"[઀-૿]"),
    NativeLanguage("mr", "Marathi", "Marathi", "मराठी", r"[ऀ-ॿ]"),
    NativeLanguage("ta", "Tamil", "Tamil", "தமிழ்", r"[஀-௿]"),
    NativeLanguage("te", "Telugu", "Telugu", "తెలుగు", r"[ఀ-౿]"),
    NativeLanguage("kn", "Kannada", "Kannada", "ಕನ್ನಡ", r"[ಀ-೿]"),
    NativeLanguage("ml", "Malayalam", "Malayalam", "മലയാളം", r"[ഀ-ൿ]"),
    NativeLanguage("ne", "Nepali", "Nepali", "नेपाली", r"[ऀ-ॿ]"),
    NativeLanguage("ar", "Arabic", "Arabisch", "العربية", r"[؀-ۿ]"),
    NativeLanguage("fa", "Persian", "Persisch", "فارسی", r"[؀-ۿ]"),
    NativeLanguage("tr", "Turkish", "Türkisch", "Türkçe",
                   bridge="connect cases to Turkish case suffixes (-i, -e, -de, -den) and its verb-final order"),
    NativeLanguage("ru", "Russian", "Russisch", "Русский", r"[Ѐ-ӿ]",
                   "compare with the Russian case system"),
    NativeLanguage("uk", "Ukrainian", "Ukrainisch", "Українська", r"[Ѐ-ӿ]",
                   "compare with the Ukrainian case system"),
    NativeLanguage("pl", "Polish", "Polnisch", "Polski", bridge="compare with the Polish case system"),
    NativeLanguage("ro", "Romanian", "Rumänisch", "Română"),
    NativeLanguage("el", "Greek", "Griechisch", "Ελληνικά", r"[Ͱ-Ͽ]",
                   "compare with the Greek case system"),
    NativeLanguage("es", "Spanish", "Spanisch", "Español"),
    NativeLanguage("pt", "Portuguese", "Portugiesisch", "Português"),
    NativeLanguage("fr", "French", "Französisch", "Français"),
    NativeLanguage("it", "Italian", "Italienisch", "Italiano"),
    NativeLanguage("nl", "Dutch", "Niederländisch", "Nederlands"),
    NativeLanguage("zh", "Chinese", "Chinesisch", "中文", r"[一-鿿]"),
    NativeLanguage("ja", "Japanese", "Japanisch", "日本語", r"[぀-ヿ一-鿿]",
                   "connect cases to the Japanese particles は, が, を, に, で"),
    NativeLanguage("ko", "Korean", "Koreanisch", "한국어", r"[가-힯]",
                   "connect cases to the Korean particles 이/가, 을/를, 에게, 에서"),
    NativeLanguage("vi", "Vietnamese", "Vietnamesisch", "Tiếng Việt"),
    NativeLanguage("id", "Indonesian", "Indonesisch", "Bahasa Indonesia"),
)


NATIVE_LANGUAGES: Mapping[str, NativeLanguage] = freeze({language.code: language for language in _LANGUAGES})


GERMAN = NativeLanguage("de", "German", "Deutsch", "Deutsch")


# Romanized Punjabi grammar questions ("Akkusativ kyu lagya?") have no Gurmukhi letters.
ROMANIZED_PUNJABI_MARKERS = (
    "kyu", "kyun", "kithon", "kive", "kiven", "hunda", "hundi", "hunde",
    "karak", "samjhao", "dasso", "daso", "vich", "aithe", "othe", "naal",
    "kehra", "kehri", "kiddan", "kida", "ch lagya", "ch kyu", "daso na",
)


# German function words that German prose is full of but explanations in other
# languages only use inside examples (articles, "mit", "in" are left out on purpose).
GERMAN_FUNCTION_WORDS = frozenset(
    "ein eine einen einem einer und oder aber ist sind wird werden nicht auch im zu von "
    "für auf sich hat haben wenn weil dass deshalb jedes jeder immer heißt".split()
)
