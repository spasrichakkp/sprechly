"""Lessons with hint-ladder exercises, and the exercise answer API."""

from __future__ import annotations

from pydantic import BaseModel

from app.schemas.tutor import HintLadder


class MiraExercise(BaseModel):
    id: str
    title: str
    instruction: str
    target_skill: str
    question: str
    options: list[str] = []
    correct_answer: str
    hints: list[HintLadder]
    explanation: str


class MiraLesson(BaseModel):
    id: str
    level: str
    title: str
    communicative_goal: str
    context: str
    vocabulary: list[dict[str, str]]
    exercises: list[MiraExercise]


class ExerciseSubmitRequest(BaseModel):
    exercise_id: str
    student_answer: str


class ExerciseResult(BaseModel):
    correct: bool
    score: float
    feedback: str
    explanation: str
    mistake_logged: bool = False
