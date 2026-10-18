"""A correction of one learner sentence for the Tafel: every mistake with its rule."""

from enum import StrEnum

from pydantic import BaseModel, Field

MAX_FIXES = 8


class LiveErrorCategory(StrEnum):
    VERB_FORM = "verb_form"
    SPELLING = "spelling"
    WORD_ORDER = "word_order"
    CASE = "case"
    GENDER = "gender"
    PREPOSITION = "preposition"
    VOCABULARY = "vocabulary"
    ADJECTIVE_ENDING = "adjective_ending"
    PLURAL = "plural"
    AUXILIARY = "auxiliary"
    SEPARABLE_VERB = "separable_verb"
    NEGATION = "negation"
    CLAUSE_STRUCTURE = "clause_structure"
    OTHER = "other"


class LiveErrorFix(BaseModel):
    wrong: str = Field(min_length=1, max_length=80)
    right: str = Field(min_length=1, max_length=80)
    category: LiveErrorCategory
    explanation: str = Field(min_length=1, max_length=220)
    # The grammar rule that was not followed, so the Tafel teaches the rule, not just the fix.
    rule_name: str = Field(default="", max_length=80)
    rule: str = Field(default="", max_length=280)
    example: str = Field(default="", max_length=160)


class LiveCorrection(BaseModel):
    original: str = Field(min_length=1, max_length=400)
    corrected: str = Field(min_length=1, max_length=400)
    fixes: list[LiveErrorFix] = Field(default_factory=list, max_length=MAX_FIXES)
    # How the whole sentence is built when its structure (not one word) was wrong.
    sentence_structure: str = Field(default="", max_length=320)
