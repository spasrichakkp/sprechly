"""Einfach Reden threads (typed and live) and their messages."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class MiraConversationSummary(BaseModel):
    id: int
    title: str
    source: str
    created_at: datetime
    updated_at: datetime
    message_count: int
    last_message: str | None = None


class MiraConversationMessages(BaseModel):
    id: int
    title: str
    source: str
    messages: list[dict[str, Any]]


class MiraConversationMessageRequest(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)
