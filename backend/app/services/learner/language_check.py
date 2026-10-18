"""Is a model's explanation written in the language the learner chose?"""

import re

from app.content.languages import GERMAN_FUNCTION_WORDS
from app.services.learner.identity import native_language

# Quoted or bracketed text is usually a German example ("mit dem Bus", (der Bus)).
_QUOTED = re.compile(r"„[^“]*“|‚[^‘]*‘|“[^”]*”|\"[^\"]*\"|'[^']*'|\*[^*]*\*|«[^»]*»|\([^)]*\)")


def written_in(text: str, code: str) -> bool:
    """False when an explanation is clearly not in the requested language.

    Scripts decide for languages with their own script; otherwise German text is
    recognised by its function words, ignoring quoted German examples. Empty text and
    German requests always pass.
    """
    if code == "de" or not text.strip():
        return True
    language = native_language(code)
    if language.script:
        return re.search(language.script, text) is not None
    words = re.findall(r"[a-zäöüß]+", _QUOTED.sub(" ", text.lower()))
    if len(words) < 12:
        return True
    return sum(word in GERMAN_FUNCTION_WORDS for word in words) / len(words) < 0.12
