"""Instructions for generating one telc Teil, for the blind solver and for repairs.

Every prompt is built from ``content/telc_written``: counts, lengths, text kinds and the
theme come from the table, so the generator, the checks and the scoring agree.
"""

import json
from datetime import date
from math import ceil
from typing import Any

from app.content.telc_written import GENERATION, SECTIONS, item_numbers
from app.models.mira import ExamLevel
from app.models.mock_exam import MockSection
from app.services.learner.identity import language_name
from app.services.mock_exam.variety import PaperContext

_SHAPES: dict[MockSection, str] = {
    MockSection.LESEN_1: (
        '{"headlines": [str × 10], "texts": [{"text": str, "answer": "a"–"j", "explanation": str} × 5]}'
    ),
    MockSection.LESEN_2: (
        '{"title": str, "text": str, "questions": [{"stem": str, "options": [str, str, str], '
        '"answer": "a"|"b"|"c", "explanation": str, "evidence": str} × 5]}'
    ),
    MockSection.LESEN_3: (
        '{"situations": [{"text": str, "answer": "a"–"l" or "x", "explanation": str} × 10], '
        '"ads": [{"title": str, "text": str} × 12]}'
    ),
    MockSection.SPRACHBAUSTEINE_1: (
        '{"title": str, "text": "<the letter with twelve gaps written as {right|wrong|wrong}>", '
        '"explanations": [str × 12, one per gap in order]}'
    ),
    MockSection.SPRACHBAUSTEINE_2: (
        '{"title": str, "text": "<the text with twelve gaps written as {word}>", "distractors": [str × 8], '
        '"explanations": [str × 12, one per gap in order]}'
    ),
    MockSection.HOEREN_1: (
        '{"clips": [{"title": str, "lines": [{"speaker": str, "voice": "female"|"male", "text": str}]} × 5], '
        '"statements": [{"text": str, "answer": "r"|"f", "explanation": str, "evidence": str} × 5]}'
    ),
    MockSection.HOEREN_2: (
        '{"clips": [{"title": str, "lines": [{"speaker": str, "voice": "female"|"male", "text": str}, …]} × 1], '
        '"statements": [{"text": str, "answer": "r"|"f", "explanation": str, "evidence": str} × 10]}'
    ),
    MockSection.HOEREN_3: (
        '{"clips": [{"title": str, "lines": [{"speaker": str, "voice": "female"|"male", "text": str}]} × 5], '
        '"statements": [{"text": str, "answer": "r"|"f", "explanation": str, "evidence": str} × 5]}'
    ),
    MockSection.SCHREIBEN: (
        '{"tasks": [{"title": str, "situation": str, "task": str, "leitpunkte": [str × 4], '
        '"formality": "informell"|"halbformell"|"formell"}]}'
    ),
}


# telc B1 keeps its distractors clearly apart; telc B2 sets them close to the key.
_HEADLINE_TRAPS = {
    ExamLevel.B1: (
        " No twin pairs: never give a right headline a near-copy distractor (the task would become 'pick the "
        "more specific one'); every headline says something different."
    ),
    ExamLevel.B2: (
        " Near misses make this a B2 task: two or three of the five wrong headlines share the topic and key "
        "words of one particular text but claim one point (cause, group, result, place or time) that this text "
        "clearly contradicts, so that careful reading rejects them without doubt; every wrong headline is on a "
        "topic one of the texts covers. The right headlines name the main idea in other, more abstract words "
        "than the text."
    ),
}
_WORD_BANK_TRAPS = {
    ExamLevel.B1: (
        " distractors = eight other words that are impossible in EVERY gap (wrong word class or a form that "
        "breaks the sentence); never a synonym or a word of the same kind that could also fit (not 'deshalb' "
        "when 'darum' is a gap word, not 'in' when 'auf' is)."
    ),
    ExamLevel.B2: (
        " distractors = eight words that look like candidates (a further preposition, a verb of similar meaning "
        "with another valency, a similar adjective or adverb) but are impossible in EVERY gap because of case, "
        "valency, collocation or meaning; never one that could also fit a gap."
    ),
}


def _length_rule(words: tuple[int, int]) -> str:
    # Small writers fall short of a bare range (seen: 145 words for "180–260"): name a target too.
    low, high = words
    return f"{low}–{high} words (aim for {(low + high) // 2}; at least {ceil(low / 14)} full sentences)"


def _rules(section: MockSection, level: ExamLevel, no_match: int, traps: bool) -> str:
    spec = GENERATION[level][section]
    words = spec.get("words")
    length = _length_rule(words) if words else ""
    trap_level = level if traps else ExamLevel.B1
    turns = (
        "short turns (2–4 sentences each)" if level is ExamLevel.B1
        else f"at least {ceil(words[0] / 45) if words else 0} turns, the guest answering in 4–6 sentences"
    )
    rules = {
        MockSection.LESEN_1: lambda: (
            f"Five texts ({spec['kinds']}), {length} each, each about a different aspect of the theme. Ten "
            "short headlines (3–8 words): five fit exactly one text each by its MAIN IDEA, paraphrased (a "
            "headline never repeats the place names or key nouns of its text, so it cannot be matched by "
            "spotting a word); five are plausible distractors that reuse words or details of the texts but do "
            "not state the main idea of ANY text. No distractor may be a true summary of any text, not even a "
            f"vaguer or less precise one.{_HEADLINE_TRAPS[trap_level]} "
            "answer = the letter of the matching headline in your list (a = first headline)."
        ),
        MockSection.LESEN_2: lambda: (
            f"One {spec['kinds']}, {length}, with a title. Five questions in the order of the text, each "
            "with three options; exactly one is supported by the text, the two distractors use words from "
            "the text but say something it does not say. Questions and options paraphrase the text: never copy "
            "a phrase of the text into an option, and never put the paragraph's key words into the question "
            "(a season, a temperature, a place such as 'im Frühjahr', 'bei über dreißig Grad'), so the place in "
            "the text cannot be found by word search. evidence = the sentence of the text that decides it, "
            "copied exactly."
        ),
        MockSection.LESEN_3: lambda: (
            f"Ten situations: one sentence each about a person who needs something (a course, a flat, a "
            f"job, a service, an event) with one or two concrete conditions, said in their own words (never "
            f"the ad's title or wording). Twelve {spec['kinds']}, "
            f"{length} each, with a title. Exactly {no_match} of the ten situations have NO fitting ad "
            "(answer \"x\"); each other situation fits exactly one ad, every ad is used at most once. "
            "Unused ads are distractors close to a situation but wrong in one detail (day, price, place, "
            "age group). answer = the letter of the fitting ad (a = first ad) or \"x\"."
        ),
        MockSection.SPRACHBAUSTEINE_1: lambda: (
            f"A {spec['kinds']} of {length} with twelve gaps, each standing for ONE word and spread over the "
            "whole text. Write every gap inside the text as {right|wrong|wrong}: the correct word first, then two wrong words of the same "
            f"kind (e.g. {{obwohl|weil|damit}}, {{dem|den|des}}). Test grammar: {spec['targets']}. "
            "Exactly one option is grammatically and logically correct. "
            "Before answering, read the whole sentence with each option: the key must sound natural to a native "
            "speaker (a relative clause about a whole clause takes 'was'), the other two must be clearly wrong "
            "(ungrammatical or illogical in THIS sentence). A variant that is also correct is never a wrong option "
            "(not selbst/selber, not a register or style variant). The letter is coherent from greeting to "
            "closing: everything it refers to (an invitation, an order, a date) is introduced first. A concessive "
            "gap (obwohl, trotzdem) needs a real expectation in the sentence that is contradicted."
        ),
        MockSection.SPRACHBAUSTEINE_2: lambda: (
            f"A {spec['kinds']} of {length} with twelve gaps, each standing for ONE word and spread over the "
            "whole text. Write every gap inside the text as {word} with the word that belongs there (twelve "
            "different words). Test "
            f"vocabulary: {spec['targets']}. Every gap must allow exactly one word of the bank: make the context "
            "decide it (a fixed preposition after a verb or noun, a case, a clause type)."
            f"{_WORD_BANK_TRAPS[trap_level]}"
        ),
        MockSection.HOEREN_1: lambda: (
            f"Five {spec['kinds']}, {length} each, one speaker (\"Sprecherin\" or \"Sprecher\") per clip, "
            "different topics within the theme. One statement per clip about its MAIN message (global "
            "understanding), never about a single number, date or detail (detail items belong in Hören Teil 3), "
            "in the same order. Paraphrase: never copy a phrase of the recording into a statement. Mix richtig "
            "and falsch (2 or 3 of each)."
        ),
        MockSection.HOEREN_2: lambda: (
            f"One {spec['kinds']}: a host and a guest of the other gender (voices female and male), "
            f"{length} in total, natural spoken German with {turns}. Ten statements "
            "about details, in the order of the interview, paraphrased (never a phrase copied from the "
            "interview); 4–6 of them richtig."
        ),
        MockSection.HOEREN_3: lambda: (
            f"Five {spec['kinds']}, {length} each, one speaker per clip; each contains one concrete piece of "
            "information (time, platform, price, phone number, new date). One statement per clip about "
            "that detail, in other words than the recording, in the same order. Mix richtig and falsch "
            "(2 or 3 of each)."
        ),
        MockSection.SCHREIBEN: lambda: _schreiben_rules(level, spec),
    }
    return rules[section]() + (_b2_extra(section, level) if traps else "")


# What telc B2 adds to a Teil, from the B2 specification (item types and typical traps).
_B2_EXTRA: dict[MockSection, str] = {
    MockSection.LESEN_1: " The five texts come from two or three themes (e.g. science, work, environment, society).",
    MockSection.LESEN_2: (
        " The article develops an argument (a view that was held, new findings, consequences) in demanding "
        "journalistic German with abstract nouns and complex sentences. The questions follow the order of the "
        "text; a stem is a question or the beginning of a sentence the options complete; the last question asks "
        "for the author's overall stance or conclusion. The three options are alike in length and style, sound "
        "reasonable and use words of the text. A wrong option distorts exactly one detail: a quantity or degree, "
        "cause and effect, a time or comparison, who holds the view, or something plausible the text does not "
        "say. Never write an absurd or extreme option that can be rejected without reading (not 'vollständig "
        "abgeschafft', 'überhaupt nicht', 'alle Probleme sind gelöst'). The right option puts the text's point "
        "in other words and is not regularly the longest."
    ),
    MockSection.LESEN_3: (
        " The ads form groups: for at least three needs there are two or three ads on the same topic that "
        "differ only in details (target group, level, dates, price, place, what is included), so every "
        "situation needs a careful comparison. Each situation is one or two sentences naming a need with one "
        "or two conditions; a distractor ad fails exactly one of them."
    ),
    MockSection.SPRACHBAUSTEINE_1: (
        " About half the gaps test grammar (relative pronoun, preposition and case, verb government, "
        "conjunction, pronoun) and half the choice between words of one kind that look alike or mean similar "
        "things (such as außerdem/eigentlich/überhaupt, übersetzen/überstehen/übertragen). "
        "Every option is a real, well-formed German word that this kind of place could take at first sight; "
        "never an obviously broken form (not 'mitgeteilt worden' after 'wurde'). Grammar, government or meaning "
        "of this sentence must rule out both wrong options, never style or nuance alone. Never offer two forms "
        "that are both correct (such as werde and würde after 'Sollte …')."
    ),
    MockSection.SPRACHBAUSTEINE_2: (
        " The words of the bank are already inflected to fit their gap, so the context (meaning, collocation, "
        "government, logic of the text) decides: prepositions, Nomen-Verb-Verbindungen, verbs, adjectives and "
        "adverbs. At least three gaps ask for a preposition and at least three for a verb or adjective that has "
        "a near-synonym in the bank."
    ),
    MockSection.HOEREN_1: (
        " The statement paraphrases the news item with synonyms or another sentence structure (passive for "
        "active, 'so viele wie noch nie' for 'neuer Rekordwert'). A falsch statement sounds close to the item and "
        "differs in one decisive point: whether something has happened or is only planned, whom it concerns, or "
        "how far it reaches; never the plain opposite."
    ),
    MockSection.HOEREN_2: (
        " The interview is one connected conversation (Moderator and one expert); the statements are in the "
        "order of the conversation. A falsch statement is partly right: the right fact with the wrong person, "
        "time, degree or reason, or an exaggeration (dauerhaft, immer, alle). One or two statements concern the "
        "guest's attitude and must be inferred."
    ),
    MockSection.HOEREN_3: (
        " Each clip is an everyday message (Durchsage, Anrufbeantworter, Radiotipp) with a change or a "
        "condition (a delay, a moved appointment, a part of a building that closes earlier) and a second detail "
        "that distracts. A falsch statement takes the change for the whole (the whole museum closes), names "
        "the old time or mixes up the two details."
    ),
}


def _b2_extra(section: MockSection, level: ExamLevel) -> str:
    return _B2_EXTRA.get(section, "") if level is ExamLevel.B2 else ""


def _schreiben_rules(level: ExamLevel, spec: Any) -> str:
    """B1: one letter, four concrete Leitpunkte. B2: two e-mails (A information, B complaint), learner picks one."""
    common = (
        "task = what to write and to whom, consistent with the stimulus (if the stimulus confirms a "
        "registration, the learner is registered, not just interested); formality = what the recipient needs. "
        "Never invent details about the learner (no name, age, home country)."
    )
    if level is ExamLevel.B1:
        return (
            f"{spec['tasks']} writing task for {spec['kinds']}. situation = the stimulus in German (a letter or "
            "e-mail received, an ad, a notice) of 40–120 words; exactly four Leitpunkte (short German phrases): "
            "at least three are concrete content points the letter must deal with (for a music course e.g. "
            "'Ratenzahlung', 'Instrument mitbringen oder leihen', 'Parkplätze', 'erste Stunde verpasst'), at most "
            f"one is a general point about the letter itself; {common}"
        )
    return (
        f"{spec['tasks']} writing tasks, each {spec['kinds']}; the two tasks are on different topics and the "
        "learner chooses one. situation = the stimulus in German (an ad or a notice the learner reacts to) of "
        "60–150 words plus one or two sentences about the learner's situation; exactly four Leitpunkte, each a "
        "short German instruction that asks for real content (e.g. 'Beschreiben Sie, …', 'Legen Sie dar, …', "
        "'Erläutern Sie, …', 'Stellen Sie weitere Fragen zu …'); the learner will treat three of them, so all "
        f"four must be worth writing about; formality \"halbformell\" or \"formell\"; {common}"
    )


def generation_prompt(
    section: MockSection,
    level: ExamLevel,
    theme: str,
    explanation_language: str,
    no_match: int,
    today: date,
    context: PaperContext | None = None,
    traps: bool = True,
) -> str:
    """``traps=False``: the Teil without what telc B2 adds to make wrong answers tempting."""
    spec = SECTIONS[section]
    numbers = item_numbers(section)
    numbering = f" Items are numbered {numbers.start}–{numbers.stop - 1} in array order." if spec["items"] else ""
    notes = "simple German" if explanation_language == "de" else language_name(explanation_language)
    variety = context.prompt_lines() if context else ""  # what earlier Teile of the paper already use
    variety = f"{variety}\n" if variety else ""
    return (
        f"You write original exam material for a telc Deutsch {level.value} mock exam: {spec['title']} "
        f"({spec['focus']}). Theme: {theme}.{numbering}\n"
        f"Write authentic standard German (Hochdeutsch) at {level.value} level, like a real telc paper: "
        "realistic names, places in Germany, Austria or Switzerland, plausible times, prices and numbers. "
        "Never copy published exam material. Do not number items yourself.\n"
        f"Today is {today:%d.%m.%Y}. Never state a plan, deadline or forecast for a year before {today.year}; "
        "prefer relative time (\"nächstes Jahr\", \"bis Ende des Jahres\", \"ab Herbst\").\n"
        f"Task rules: {_rules(section, level, no_match, traps)}\n"
        f"{variety}"
        f"Every explanation: one or two sentences in {notes}, quoting the German words that decide the "
        "answer and giving the actual reason in this sentence. Never reject an option with a rule the sentence "
        "already meets (if the clause is already verb-final, 'needs verb-final' is not the reason). Never name "
        "an option by its letter (the options are shuffled later).\n"
        f"Return JSON only, in exactly this shape:\n{_SHAPES[section]}"
    )


def generation_message(section: MockSection) -> str:
    return f"Write {SECTIONS[section]['title']} now."


def solver_prompt(section: MockSection, level: ExamLevel) -> str:
    spec = SECTIONS[section]
    choices = (
        'the options are "r" (richtig) and "f" (falsch)'
        if spec["skill"] == "hoeren"
        else f"the options are the letters {', '.join(spec['answers'])}"
    )
    hint = ' "x" (no ad fits) is defensible only when no ad fits the situation.' if section is MockSection.LESEN_3 else ""
    return (
        f"You are a careful, highly proficient candidate in a telc Deutsch {level.value} exam, "
        f"{spec['title']}. {spec['instruction']}\nCheck every item using only the material; {choices}.{hint} "
        "For Hören you get the transcript instead of the audio.\n"
        "Read every item in full with each option. For each item list EVERY option a careful candidate "
        "could defend from the material, not only the best one: an option that is true but less precise or "
        "less specific still counts as defensible. List one option when exactly one fits and an empty list "
        "when none fits. A fair exam item has exactly one defensible option.\n"
        'Return JSON only: {"answers": {"<item number>": ["<option>", …]}}'
    )


def solver_message(material: dict[str, Any]) -> str:
    return json.dumps(material, ensure_ascii=False)


def _verdict(number: str, key: str, options: list[str]) -> str:
    listed = " and ".join(options)
    if len(options) > 1 and key in options:
        return f"- item {number}: options {listed} can all be defended from the material; make exactly one fit"
    if len(options) > 1:
        return (f"- item {number}: the key says \"{key}\", but a careful candidate defends {listed} instead; "
                "make exactly one option fit")
    if options:
        return f"- item {number}: the key says \"{key}\", but a careful candidate chose \"{options[0]}\""
    return f"- item {number}: the key says \"{key}\", but a careful candidate found no option that fits"


def repair_message(
    section: MockSection, content_json: str, disagreements: dict[str, tuple[str, list[str]]]
) -> str:
    lines = "\n".join(_verdict(number, key, options) for number, (key, options) in disagreements.items())
    return (
        f"Here is a generated {SECTIONS[section]['title']} with its answer key:\n{content_json}\n\n"
        f"An independent candidate solved it without the key and disagreed on these items:\n{lines}\n"
        "For each listed item make exactly one answer clearly right from the material alone: change "
        "the item, its options, the text or the key, whichever makes the task fair (an option that is true "
        "but less precise also counts as right, so rewrite or replace it). Keep all other items and every "
        "rule above. Return the full corrected JSON in the same shape."
    )
