"""What the browser (and the blind solver) may see of a Teil.

``public_content`` numbers the items the telc way and leaves out keys, explanations
and, for Hören, the transcript. ``item_results`` is the review after scoring: the
learner's answer, the key, why, and the line of the text that decides it.
"""

from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel

from app.content.telc_written import GENERATION, LETTERS, WRITING_FORM, item_numbers
from app.models.mira import ExamLevel
from app.models.mock_exam import MockSection
from app.schemas.mock_exam import (
    HoerenContent,
    Lesen1Content,
    Lesen2Content,
    Lesen3Content,
    SchreibenContent,
    Sprachbausteine1Content,
    Sprachbausteine2Content,
)
from app.services.mock_exam.scoring import answer_key

TASK_LETTERS = "AB"


def _lettered(values: list[str]) -> list[dict[str, str]]:
    return [{"letter": LETTERS[index], "text": value} for index, value in enumerate(values)]


def neutral_clip_title(index: int, count: int) -> str:
    """What a candidate sees instead of a clip's real title, which would give away what it is about."""
    return "Gespräch" if count == 1 else f"Text {index + 1}"


def _clips(content: HoerenContent, section: MockSection, include_transcript: bool) -> list[dict[str, Any]]:
    clips = []
    for index, clip in enumerate(content.clips):
        # The real title only with the transcript (after scoring, in the review and the solutions).
        title = clip.title if include_transcript else neutral_clip_title(index, len(content.clips))
        entry: dict[str, Any] = {"index": index, "title": title}
        if include_transcript:
            entry["lines"] = [line.model_dump() for line in clip.lines]
        clips.append(entry)
    return clips


def public_content(
    section: MockSection, content: BaseModel, level: ExamLevel, *, include_transcript: bool = False
) -> dict[str, Any]:
    numbers = list(item_numbers(section))
    if isinstance(content, Lesen1Content):
        return {
            "headlines": _lettered(content.headlines),
            "texts": [{"number": n, "text": t.text} for n, t in zip(numbers, content.texts, strict=False)],
        }
    if isinstance(content, Lesen2Content):
        return {
            "title": content.title,
            "text": content.text,
            "questions": [
                {"number": n, "stem": q.stem, "options": _lettered(q.options)}
                for n, q in zip(numbers, content.questions, strict=False)
            ],
        }
    if isinstance(content, Lesen3Content):
        return {
            "situations": [{"number": n, "text": s.text} for n, s in zip(numbers, content.situations, strict=False)],
            "ads": [{"letter": LETTERS[i], "title": ad.title, "text": ad.text} for i, ad in enumerate(content.ads)],
        }
    if isinstance(content, Sprachbausteine1Content):
        return {
            "title": content.title,
            "text": content.text,
            "gaps": [{"number": n, "options": _lettered(g.options)} for n, g in zip(numbers, content.gaps, strict=False)],
        }
    if isinstance(content, Sprachbausteine2Content):
        return {
            "title": content.title,
            "text": content.text,
            "words": _lettered(content.words),
            "gaps": [{"number": n} for n in numbers[: len(content.gaps)]],
        }
    if isinstance(content, HoerenContent):
        single = len(content.clips) == 1
        return {
            "clips": _clips(content, section, include_transcript),
            "statements": [
                {"number": n, "text": s.text, "clip": 0 if single else index}
                for index, (n, s) in enumerate(zip(numbers, content.statements, strict=False))
            ],
        }
    if isinstance(content, SchreibenContent):
        return {
            "min_words": GENERATION[level][MockSection.SCHREIBEN]["min_words"],
            **WRITING_FORM[level],  # form (letter/email), leitpunkte_rule, frame
            "tasks": [
                {"letter": TASK_LETTERS[i], **task.model_dump()} for i, task in enumerate(content.tasks)
            ],
        }
    raise TypeError(f"unknown content for {section}")


def _explanations(content: BaseModel) -> list[tuple[str, str]]:
    if isinstance(content, Lesen1Content):
        return [(t.explanation, "") for t in content.texts]
    if isinstance(content, Lesen2Content):
        return [(q.explanation, q.evidence) for q in content.questions]
    if isinstance(content, Lesen3Content):
        return [(s.explanation, "") for s in content.situations]
    if isinstance(content, (Sprachbausteine1Content, Sprachbausteine2Content)):
        return [(g.explanation, "") for g in content.gaps]
    if isinstance(content, HoerenContent):
        return [(s.explanation, s.evidence) for s in content.statements]
    return []


def item_results(section: MockSection, content: BaseModel, answers: Mapping[str, str]) -> list[dict[str, Any]]:
    key = answer_key(section, content)
    results = []
    for (number, right), (explanation, evidence) in zip(key.items(), _explanations(content), strict=False):
        given = answers.get(number, "").strip().lower()
        results.append({
            "number": int(number),
            "given": given,
            "answer": right,
            "correct": given == right,
            "explanation": explanation,
            "evidence": evidence,
        })
    return results


def solver_material(section: MockSection, content: BaseModel, level: ExamLevel) -> dict[str, Any]:
    """The Teil as a candidate sees it; Hören with the transcript, since the solver cannot listen."""
    return public_content(section, content, level, include_transcript=True)
