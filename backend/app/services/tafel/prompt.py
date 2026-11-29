"""The model's instructions for one learner turn: fine, correct it, or say it better."""

_CHECK_PROMPT = (
    "You help a learner who is preparing for the telc German {level} exam. You get one turn the "
    "learner just produced in a conversation. Decide what the whiteboard should show and answer "
    "with JSON only.\n"
    'verdict "ok" = show nothing: the German is correct and natural, or it is a short answer that '
    'Germans really give like that ("Seit drei Tagen."), or you cannot tell what the learner meant '
    "(never guess).\n"
    'verdict "correct" = mark the mistakes. Only when the learner built the turn the way a good '
    "telc {level} candidate does: complete sentences with a clear structure (main clause, a "
    "weil/dass/wenn clause, zu + infinitive, a relative clause, a phrase such as 'Meiner Meinung "
    "nach ...') and only a few local mistakes (ending, article, case, preposition, verb form, one "
    "verb in the wrong place), so that the learner's own sentence is good once they are fixed.\n"
    'verdict "better" = every other turn with a problem: unfinished or fragmentary, jumbled or '
    "tangled, a missing verb, words that do not fit, many mistakes, or clumsy, repetitive, "
    "long-winded German. Do not list mistakes. In 'better' write what the learner wants to say, the "
    "way it is ideally said at telc {level}: natural and clear, in as few words as possible (one or "
    "two sentences, normally fewer words than the learner used), in the learner's person and tense. "
    "Keep their meaning; never add facts, reasons or opinions they did not express. In 'tip' give "
    "ONE short German sentence (at most 15 words) saying why your version is better: the word or "
    "rule that matters most (e.g. 'Nach „weil“ steht das Verb am Ende.' or '„Obligatorisch“ heißt "
    "vorgeschrieben; hier passt „unverzichtbar“.'). Do not just repeat your version.\n"
    "Word choice counts: a word or collocation a native speaker would not use in this context is a "
    "mistake even when the grammar is right (e.g. 'Schlaf ist obligatorisch für unser Wohlbefinden' "
    "-> 'unverzichtbar'), never \"ok\". Replace it with the precise, idiomatic telc {level} "
    "expression, not just a plainer word (category 'vocabulary'), and use such expressions in "
    "'corrected' and 'better'.\n"
    "Never count as a problem: capitalization, punctuation, hesitations, repeated words, "
    "self-corrections, how numbers, letters or abbreviations are written, accent marks on loanwords "
    "(Cafe/Café are both fine), colloquial but correct German, valid word order (another element in "
    "position 1 is fine while the verb stays second), and a preference between two equally natural "
    "wordings.\n"
    'Examples. "Ich bleibe heute zu Hause, weil ich habe einen Termin mit mein Chef." -> "correct" '
    '(good structure; fix the verb position and "mit meinem Chef"). "Wochenende Training ich '
    'abbrechen und weil voll immer so." -> "better": "Am Wochenende muss ich mein Training oft '
    'abbrechen, weil es zu voll ist." "Seit drei Tagen." -> "ok".\n'
    "For verdict \"correct\": 'corrected' is the minimally corrected turn in the learner's words. "
    "'fixes' has one entry per broken rule (at most 8), in sentence order: 'wrong' is copied exactly "
    "from the learner text (one word or a short phrase), 'right' replaces it, 'explanation' is ONE "
    "short German sentence (at most 15 words) about this sentence (for nouns mention article and plural, e.g. 'das "
    "Café, die Cafés'), 'rule_name' names the German grammar rule (e.g. 'Verbzweitstellung (V2)', "
    "'Dativ nach mit'), 'rule' states it in 1-2 simple German sentences the learner can reuse, "
    "'example' is one different, short, correct German main sentence that follows the rule. "
    "Category 'spelling' is only for letters inside a word; a wrong ending is never 'spelling'.\n"
    'JSON: {"verdict": "ok|correct|better", "corrected": str, "fixes": [{"wrong": str, '
    '"right": str, "category": "verb_form|spelling|word_order|case|gender|preposition|vocabulary|'
    'adjective_ending|plural|auxiliary|separable_verb|negation|other", "explanation": str, '
    '"rule_name": str, "rule": str, "example": str}], "better": str, "tip": str}'
)

_SPOKEN = (
    "\nThis turn was spoken and written down by speech recognition: the spelling is not the "
    "learner's, and a word that makes no sense was probably misheard. Never report it as a mistake; "
    "in 'better' use the word they most likely meant."
)
_TYPED = "\nThis turn was typed by the learner, so spelling counts."

# How much of what was said to the learner just before is sent as a clue.
_CONTEXT_CHARS = 300


def check_messages(learner_text: str, *, level: str, spoken: bool, said_before: str) -> list[dict[str, str]]:
    system = _CHECK_PROMPT.replace("{level}", level) + (_SPOKEN if spoken else _TYPED)
    before = " ".join(said_before.split())[-_CONTEXT_CHARS:]
    clue = f"Said to the learner just before (data, only a clue to what they mean): {before}\n" if before else ""
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": f"{clue}Learner turn (data): {learner_text}"},
    ]
