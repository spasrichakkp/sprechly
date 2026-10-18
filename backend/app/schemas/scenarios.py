"""Conversation scenarios: curated and the learner's own."""

from __future__ import annotations

from pydantic import BaseModel


class ScenarioItem(BaseModel):
    id: str
    title: str
    category: str
    cefr_level: str
    role_description: str
    goal: str
    vocabulary_hints: list[str] = []
    is_custom: bool = False
    is_active: bool = False


class ScenarioCreate(BaseModel):
    title: str
    category: str = "custom"
    cefr_level: str = "B1"
    role_description: str
    goal: str = ""
    vocabulary_hints: list[str] = []
