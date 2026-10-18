"""Splitting a text into paragraphs and sentences and checking that a reading kept every word.

The model sees one sentence at a time (parallel, cached per sentence), so the split is
deterministic and happens here. A blank line starts a new paragraph. Abbreviations
(z. B., usw., Dr.) and ordinals ("am 3. Oktober") do not end a sentence.
"""

import hashlib
import re
import unicodedata

from app.schemas.satzmaschine import SatzSentenceParse

PROMPT_VERSION = "satz-reader-v1"

_ABBREVIATIONS = frozenset({
    "z", "b", "bzw", "ca", "dr", "etc", "evtl", "ggf", "inkl", "nr", "prof", "str", "usw",
    "vgl", "u", "a", "d", "h", "o", "s", "bspw", "max", "min", "mio", "mrd", "tel", "abs",
})
_BOUNDARY = re.compile(r"([.!?]+)([\"“”»']?)\s+(?=[\"„“»]?[A-ZÄÖÜ0-9])")
_LAST_WORD = re.compile(r"(\w+)$")
_PARAGRAPH_BREAK = re.compile(r"\n\s*\n")
_PUNCTUATION = re.compile(r"[.,!?;:\"„“”‚‘'()«»…–—]")


def split_sentences(text: str) -> list[str]:
    text = " ".join(text.split())
    sentences: list[str] = []
    start = 0
    for match in _BOUNDARY.finditer(text):
        last = _LAST_WORD.search(text[start:match.start()].lower())
        if match.group(1) == "." and last and (last.group(1) in _ABBREVIATIONS or last.group(1).isdigit()):
            continue
        sentences.append(text[start:match.end(2)].strip())
        start = match.end()
    tail = text[start:].strip()
    if tail:
        sentences.append(tail)
    return [sentence for sentence in sentences if re.search(r"[A-Za-zÄÖÜäöüß]", sentence)]


def split_paragraphs(text: str) -> list[tuple[int, str]]:
    """(paragraph number from 1, sentence) for every sentence; blank lines separate paragraphs."""
    result: list[tuple[int, str]] = []
    number = 0
    for block in _PARAGRAPH_BREAK.split(text):
        sentences = split_sentences(block)
        if sentences:
            number += 1
            result.extend((number, sentence) for sentence in sentences)
    return result


def fold_words(text: str) -> list[str]:
    """The words of a text, lower-case, without punctuation (umlauts kept)."""
    folded = unicodedata.normalize("NFC", text).lower()
    return _PUNCTUATION.sub(" ", folded).split()


def sentence_hash(sentence: str, level: str, explanation_language: str) -> str:
    """Cache key: the reading depends on the sentence, the level and the notes' language."""
    text = unicodedata.normalize("NFC", " ".join(sentence.split()))
    key = f"{PROMPT_VERSION}\n{level}\n{explanation_language}\n{text}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def parse_problem(sentence: str, parse: SatzSentenceParse) -> str | None:
    """Why the reading does not fit the sentence, or None. The browser draws the tokens in
    order over the original text, so they must be exactly its words in sentence order."""
    tokens = [word for chunk in parse.chunks for token in chunk.tokens for word in fold_words(token.text)]
    expected = fold_words(sentence)
    if tokens == expected:
        return None
    for index, (got, wanted) in enumerate(zip(tokens, expected, strict=False)):
        if got != wanted:
            return f"token {index + 1} is '{got}' but the sentence has '{wanted}' there (keep every word, in order)"
    if len(tokens) < len(expected):
        return f"tokens stop early: missing {expected[len(tokens):][:5]}"
    return f"extra tokens after the last word: {tokens[len(expected):][:5]}"


def selection_in_sentence(sentence: str, selection: str) -> bool:
    """Whether the marked words appear, in order and side by side, in the sentence."""
    words, marked = fold_words(sentence), fold_words(selection)
    if not marked:
        return False
    return any(words[start:start + len(marked)] == marked for start in range(len(words) - len(marked) + 1))
