"""What the Tafel shows for one learner turn: its mistakes, or a better way to say it."""

from enum import StrEnum

from pydantic import BaseModel, Field

MAX_FIXES = 8
MAX_TIP_CHARS = 200


class CorrectionKind(StrEnum):
    FIX = "fix"  # the learner's sentence holds up: its mistakes are marked, with their rules
    REWRITE = "rewrite"  # it does not: Mira's short, natural version, without a mistake list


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
    # Cards saved before there were two kinds are all fixes.
    kind: CorrectionKind = CorrectionKind.FIX
    original: str = Field(min_length=1, max_length=400)
    # The minimally corrected sentence (fix) or the better version (rewrite).
    corrected: str = Field(min_length=1, max_length=400)
    fixes: list[LiveErrorFix] = Field(default_factory=list, max_length=MAX_FIXES)
    # A rewrite's reusable sentence pattern.
    tip: str = Field(default="", max_length=MAX_TIP_CHARS)
