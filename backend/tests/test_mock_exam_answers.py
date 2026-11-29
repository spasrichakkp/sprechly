"""Generator replies from small models: marked gaps, answers given as text, useful schema errors."""

import random

import pytest
from pydantic import ValidationError

from app.models.mira import ExamLevel
from app.models.mock_exam import MockSection
from app.schemas.mock_exam import Lesen2Content, Sprachbausteine1Content, Sprachbausteine2Content
from app.services.mock_exam.answers import from_marked_gaps, letters_from_text, reply_problem
from app.services.mock_exam.checks import content_problem
from app.services.mock_exam.scoring import answer_key
from app.services.mock_exam.shuffle import shuffled

FILLER = " ".join(["Wir"] * 12)


def _sb1_text(gaps: int) -> str:
    return " ".join(f"{FILLER} {{weil|obwohl|damit}} kommt." for _ in range(gaps))


def test_sprachbausteine_1_gaps_in_braces_are_numbered_and_keyed():
    data = {"title": "Brief", "text": _sb1_text(10), "explanations": [f"Grund {n}" for n in range(10)]}
    content = Sprachbausteine1Content.model_validate(from_marked_gaps(MockSection.SPRACHBAUSTEINE_1, data))
    assert [f"[{n}]" in content.text for n in range(21, 31)] == [True] * 10
    assert "{" not in content.text
    assert content.gaps[0].options == ["weil", "obwohl", "damit"] and content.gaps[0].answer == "a"
    assert content.gaps[3].explanation == "Grund 3"
    mixed = shuffled(content, random.Random(3))  # the right word first must not survive into the paper
    assert content_problem(MockSection.SPRACHBAUSTEINE_1, ExamLevel.B1, mixed) is None
    assert all(gap.options[ord(gap.answer) - 97] == "weil" for gap in mixed.gaps)


def test_extra_gaps_are_filled_in_and_too_few_are_reported():
    data = {"text": _sb1_text(12), "explanations": []}
    content = Sprachbausteine1Content.model_validate(from_marked_gaps(MockSection.SPRACHBAUSTEINE_1, data))
    assert len(content.gaps) == 10 and content.text.count("weil kommt") == 2
    with pytest.raises(ValueError, match="only 8 gaps written in braces"):
        from_marked_gaps(MockSection.SPRACHBAUSTEINE_1, {"text": _sb1_text(8)})
    ten_words = " ".join(f"{FILLER} {{Wort{n}}} Ende." for n in range(10))
    with pytest.raises(ValueError, match="give 5 distractors"):
        from_marked_gaps(MockSection.SPRACHBAUSTEINE_2, {"text": ten_words, "distractors": ["ohne"]})
    with pytest.raises(ValueError, match="only 1 gaps written in braces .* a different word in every gap"):
        from_marked_gaps(MockSection.SPRACHBAUSTEINE_2, {"text": _sb1_text(10).replace("|obwohl|damit", "")})


def test_sprachbausteine_2_builds_the_word_bank_from_the_gaps():
    gap_words = ["auf", "mit", "trotzdem", "seit", "bei", "über", "zwischen", "deshalb", "für", "nach"]
    text = " ".join(f"{FILLER} {{{word}}} Ende." for word in gap_words)
    data = {"text": text, "distractors": ["ohne", "gegen", "sobald", "wobei", "statt"], "explanations": []}
    content = Sprachbausteine2Content.model_validate(from_marked_gaps(MockSection.SPRACHBAUSTEINE_2, data))
    mixed = shuffled(content, random.Random(5))
    assert content_problem(MockSection.SPRACHBAUSTEINE_2, ExamLevel.B1, mixed) is None
    key = answer_key(MockSection.SPRACHBAUSTEINE_2, mixed)
    assert [mixed.words[ord(key[str(n)]) - 97] for n in range(31, 41)] == gap_words


def test_a_word_stands_only_once_in_the_bank():
    gap_words = ["auf", "mit", "Auf", "seit", "bei", "über", "zwischen", "deshalb", "für", "nach", "wegen", "trotz"]
    text = " ".join(f"{FILLER} {{{word}}} Ende{n}." for n, word in enumerate(gap_words))
    data = {
        "text": text, "explanations": [f"Grund {n}" for n in range(12)],
        "distractors": ["mit", "ohne", "Ohne", "gegen", "sobald", "wobei", "statt", "trotz"],
    }
    content = Sprachbausteine2Content.model_validate(from_marked_gaps(MockSection.SPRACHBAUSTEINE_2, data))
    assert content_problem(MockSection.SPRACHBAUSTEINE_2, ExamLevel.B1, shuffled(content, random.Random(1))) is None
    assert content.words[:10] == ["auf", "mit", "seit", "bei", "über", "zwischen", "deshalb", "für", "nach", "wegen"]
    assert content.words[10:] == ["ohne", "gegen", "sobald", "wobei", "statt"]
    assert f"{FILLER} Auf Ende2." in content.text  # the repeated word is filled in, a spare gap takes its place
    assert content.gaps[2].explanation == "Grund 3"  # explanations stay with their gap


def test_a_repair_in_the_stored_shape_is_left_alone():
    stored = {"text": "Text [21]", "gaps": [{"options": ["a", "b", "c"], "answer": "b"}]}
    assert from_marked_gaps(MockSection.SPRACHBAUSTEINE_1, dict(stored)) == stored


def test_answers_given_as_text_become_letters():
    data = {"questions": [
        {"stem": "?", "options": ["im Mai", "im Juni", "im Juli"], "answer": "im Juni"},
        {"stem": "?", "options": ["ja", "nein", "vielleicht"], "answer": "c) vielleicht"},
        {"stem": "?", "options": ["x", "y", "z"], "answer": "b"},
    ]}
    fixed = letters_from_text(MockSection.LESEN_2, data)
    assert [q["answer"] for q in fixed["questions"]] == ["b", "c", "b"]
    lesen3 = {"ads": [{"title": "Yoga am Abend"}, {"title": "Wohnung frei"}],
              "situations": [{"text": "…", "answer": "Wohnung frei"}, {"text": "…", "answer": "x"}]}
    assert [s["answer"] for s in letters_from_text(MockSection.LESEN_3, lesen3)["situations"]] == ["b", "x"]


def test_schema_errors_name_the_field_and_the_value_given():
    try:
        Lesen2Content.model_validate({"title": "", "text": "t", "questions": [{"stem": "?", "options": ["a"], "answer": "zum"}]})
    except ValidationError as err:
        problem = reply_problem(err)
    assert "questions.0.answer" in problem and "'zum'" in problem
    assert reply_problem(ValueError("the reply was not one JSON object")) == "the reply was not one JSON object"
