"""Grammar explanations of Mira's offline engine (used when no model is available).

Written explanations exist in Punjabi and English, for the dative and for the
accusative; ``{name}`` in the spoken texts is the learner's name. Each comes with the
two board notes Mira draws (a rule card and a sentence bracket).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any


@dataclass(frozen=True)
class OfflineExplanation:
    explanation_text: str
    german_text: str
    translation: str
    board_notes: tuple[Mapping[str, Any], ...]


# Words that make a typed message a grammar question (any language).
GRAMMAR_QUESTION_KEYWORDS = ("explain", "why", "warum", "akkusativ", "dativ", "kasus", "grammatik", "rule", "verb", "satzklammer", "ਸਮਝਾਓ", "ਕਿਉਂ", "ਕਿੱਥੋਂ")

# (explanation language, topic) -> explanation; topic is "dativ" or "akkusativ".
GRAMMAR_EXPLANATIONS: Mapping[tuple[str, str], OfflineExplanation] = MappingProxyType({
    ("pa", "dativ"): OfflineExplanation(
        explanation_text=(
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
        ),
        german_text=(
            "Sehr aufmerksam gefragt, {name}! Der Dativ ist der 3. Kasus im Deutschen und zeigt den Empfänger einer Handlung (Wem?) "
            "oder eine feste Position (Wo?), im Unterschied zum Akkusativ. Zum Beispiel: 'Ich gebe dem Vermieter die Kaution'. "
            "Schau auf die Tafel, ich habe dir die Dativ-Regeln und Artikel aufgeschrieben!"
        ),
        translation="Very perceptive question, {name}! The dative marks the recipient of an action (To whom?) or a fixed location (Where?). For example: 'I give the landlord the deposit'. Look at the board, I have written down the dative rules and articles for you!",
        board_notes=(
            dict(
                action="create_sticky",
                x=120.0,
                y=100.0,
                color="#bae6fd",
                title="Dativ (ਸੰਪ੍ਰਦਾਨ ਕਾਰਕ - Wem?)",
                text="Dativ Formen:\n• der -> dem (dem Vermieter)\n• die -> der (der Kollegin)\n• das -> dem (dem Kind)\n• Plural: den + n (den Freunden)\n\nFeste Dativ-Präpositionen:\naus, bei, mit, nach, seit, von, zu!"
            ),
            dict(
                action="create_sentence_bracket",
                x=120.0,
                y=340.0,
                bracket_data={
                    "vorfeld": "Ich",
                    "verb": "gebe",
                    "mittelfeld": "dem Vermieter (Dativ) die Unterlagen (Akk)",
                    "satzende": "."
                }
            ),
        ),
    ),
    ("pa", "akkusativ"): OfflineExplanation(
        explanation_text=(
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
        ),
        german_text=(
            "Ausgezeichnete Grammatikfrage, {name}! Im Deutschen verändert sich im Akkusativ nur der maskuline Artikel: "
            "aus 'der' wird 'den'. Zum Beispiel: 'Ich sehe den Vermieter'. Auf der Tafel siehst du die genaue Satzklammer!"
        ),
        translation="Excellent grammar question, {name}! In German, only the masculine article changes in the accusative: 'der' becomes 'den'. For example: 'I see the landlord'. On the board you see the exact sentence bracket!",
        board_notes=(
            dict(
                action="create_sticky",
                x=120.0,
                y=100.0,
                color="#fef08a",
                title="Akkusativ (ਕਰਮ ਕਾਰਕ - Wen/Was?)",
                text="Akkusativ Merkhilfe:\n• der -> DEN (Nur Maskulin ändert sich!)\n• die -> DIE\n• das -> DAS\n• Plural -> DIE\n\nPräpositionen:\nbis, durch, für, gegen, ohne, um!"
            ),
            dict(
                action="create_sentence_bracket",
                x=120.0,
                y=340.0,
                bracket_data={
                    "vorfeld": "Ich",
                    "verb": "suche",
                    "mittelfeld": "den Vermieter (Akkusativ)",
                    "satzende": "."
                }
            ),
        ),
    ),
    ("en", "dativ"): OfflineExplanation(
        explanation_text=(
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
        ),
        german_text=(
            "Hervorragende Frage, {name}! Der Dativ markiert im Deutschen den Empfänger (Wem?) "
            "sowie feste Ortsangaben (Wo?) und folgt festen Präpositionen wie 'mit', 'bei' und 'zu'. "
            "Ich zeichne dir das genaue Schema jetzt auf die Tafel!"
        ),
        translation="Outstanding question, {name}! In German, the dative marks the recipient (To whom?) as well as fixed locations (Where?) and follows fixed prepositions like 'mit', 'bei', and 'zu'. I am drawing the exact diagram on the board for you now!",
        board_notes=(
            dict(
                action="create_sticky",
                x=120.0,
                y=100.0,
                color="#bae6fd",
                title="Dativ Matrix & Prepositions",
                text="Dative Changes:\n• der -> dem\n• die -> der\n• das -> dem\n• Plural: den + n\n\nAlways Dative:\naus, bei, mit, nach, seit, von, zu"
            ),
            dict(
                action="create_sentence_bracket",
                x=120.0,
                y=340.0,
                bracket_data={
                    "vorfeld": "Ich",
                    "verb": "antworte",
                    "mittelfeld": "dem Vermieter (Dativ)",
                    "satzende": "höflich."
                }
            ),
        ),
    ),
    ("en", "akkusativ"): OfflineExplanation(
        explanation_text=(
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
        ),
        german_text=(
            "Sehr gut mitgedacht! Im Akkusativ wird nur der maskuline Artikel verändert: 'der' wird zu 'den'. "
            "Feminine und neutrale Nomen behalten ihre Form. Sieh dir die Satzklammer auf der Tafel an!"
        ),
        translation="Very well thought through! In the accusative, only the masculine article changes: 'der' becomes 'den'. Feminine and neuter nouns retain their form. Take a look at the sentence bracket on the board!",
        board_notes=(
            dict(
                action="create_sticky",
                x=120.0,
                y=100.0,
                color="#fef08a",
                title="Accusative Golden Rule",
                text="Accusative (Direct Object):\n• der -> DEN (only masculine changes!)\n• die -> DIE\n• das -> DAS\n• ein -> einen (maskulin)"
            ),
            dict(
                action="create_sentence_bracket",
                x=120.0,
                y=340.0,
                bracket_data={
                    "vorfeld": "Heute",
                    "verb": "besichtige",
                    "mittelfeld": "ich die Wohnung (Akkusativ)",
                    "satzende": "."
                }
            ),
        ),
    ),
})
