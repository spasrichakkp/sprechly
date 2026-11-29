"""Einfach Reden threads (``conversations``) and their messages (``chat_history``)."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat_history import ChatHistory
from app.models.conversation import Conversation

# Threads of typed (mira_text) and live (mira_voice) talks with Mira.
MIRA_SOURCES = ("mira_text", "mira_voice")


@dataclass(frozen=True)
class ThreadStats:
    message_count: int
    last_message: str | None
    first_user_message: str | None


async def get_owned_conversation(
    db: AsyncSession, user_id: int, conversation_id: int
) -> Conversation | None:
    """The learner's Mira thread with this id, or None (another user's or not a Mira thread)."""
    conversation = await db.get(Conversation, conversation_id)
    if conversation is None or conversation.user_id != user_id or conversation.source not in MIRA_SOURCES:
        return None
    return conversation


async def list_conversations(db: AsyncSession, user_id: int) -> Sequence[Conversation]:
    rows = await db.scalars(
        select(Conversation)
        .where(Conversation.user_id == user_id, Conversation.source.in_(MIRA_SOURCES))
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
    )
    return rows.all()


async def thread_stats(db: AsyncSession, user_id: int, conversation_ids: Iterable[int]) -> dict[int, ThreadStats]:
    """Per thread: message count, latest non-empty message, first non-empty learner message.

    Two aggregate queries instead of loading every message of every thread.
    """
    ids = list(conversation_ids)
    if not ids:
        return {}
    has_text = and_(ChatHistory.content.is_not(None), ChatHistory.content != "")
    aggregates = (
        await db.execute(
            select(
                ChatHistory.conversation_id,
                func.count(ChatHistory.id),
                func.max(case((has_text, ChatHistory.id))),
                func.min(case((and_(has_text, ChatHistory.role == "user"), ChatHistory.id))),
            )
            .where(ChatHistory.conversation_id.in_(ids), ChatHistory.user_id == user_id)
            .group_by(ChatHistory.conversation_id)
        )
    ).all()
    wanted = {message_id for row in aggregates for message_id in row[2:] if message_id is not None}
    texts: dict[int, str] = {}
    if wanted:
        texts = dict(
            (await db.execute(select(ChatHistory.id, ChatHistory.content).where(ChatHistory.id.in_(wanted)))).all()
        )
    return {
        conversation_id: ThreadStats(
            message_count=count,
            last_message=texts[last_id][:180] if last_id is not None else None,
            first_user_message=texts.get(first_user_id) if first_user_id is not None else None,
        )
        for conversation_id, count, last_id, first_user_id in aggregates
    }


async def thread_messages(db: AsyncSession, user_id: int, conversation_id: int) -> Sequence[ChatHistory]:
    rows = await db.scalars(
        select(ChatHistory)
        .where(ChatHistory.user_id == user_id, ChatHistory.conversation_id == conversation_id)
        .order_by(ChatHistory.created_at.asc(), ChatHistory.id.asc())
    )
    return rows.all()


async def recent_turns(
    db: AsyncSession, user_id: int, conversation_id: int, limit: int
) -> list[tuple[str, str]]:
    """The thread's latest (role, content) pairs, newest first."""
    rows = await db.execute(
        select(ChatHistory.role, ChatHistory.content)
        .where(ChatHistory.user_id == user_id, ChatHistory.conversation_id == conversation_id)
        .order_by(ChatHistory.created_at.desc(), ChatHistory.id.desc())
        .limit(limit)
    )
    return [(role, content) for role, content in rows.all()]


async def messages_by_thread(
    db: AsyncSession, user_id: int, conversation_ids: Iterable[int]
) -> dict[int, list[ChatHistory]]:
    """Every message of the threads in one query, grouped by thread (oldest first)."""
    ids = list(conversation_ids)
    grouped: dict[int, list[ChatHistory]] = {conversation_id: [] for conversation_id in ids}
    if not ids:
        return grouped
    rows = await db.scalars(
        select(ChatHistory)
        .where(ChatHistory.user_id == user_id, ChatHistory.conversation_id.in_(ids))
        .order_by(ChatHistory.created_at, ChatHistory.id)
    )
    for message in rows.all():
        grouped[message.conversation_id].append(message)
    return grouped


def add_message(db: AsyncSession, user_id: int, conversation_id: int, role: str, content: str) -> None:
    db.add(
        ChatHistory(
            user_id=user_id,
            conversation_id=conversation_id,
            role=role,
            content=content,
            target_language="de",
        )
    )


async def new_conversation(db: AsyncSession, user_id: int, title: str, source: str) -> Conversation:
    """A new thread with its id assigned (flushed, not committed)."""
    conversation = Conversation(user_id=user_id, title=title, source=source, target_language="de")
    db.add(conversation)
    await db.flush()
    return conversation


async def conversations_by_creation(db: AsyncSession, user_id: int) -> Sequence[Conversation]:
    rows = await db.scalars(
        select(Conversation)
        .where(Conversation.user_id == user_id, Conversation.source.in_(MIRA_SOURCES))
        .order_by(Conversation.created_at)
    )
    return rows.all()


def _mira_messages(user_id: int, exclude_conversation_id: int | None) -> list[Any]:
    conditions: list[Any] = [
        ChatHistory.user_id == user_id,
        Conversation.user_id == user_id,
        Conversation.source.in_(MIRA_SOURCES),
    ]
    if exclude_conversation_id is not None:
        conditions.append(ChatHistory.conversation_id != exclude_conversation_id)
    return conditions


async def last_turns_per_thread(
    db: AsyncSession, user_id: int, per_thread: int, exclude_conversation_id: int | None = None
) -> list[tuple[int, str, str, str]]:
    """(conversation_id, role, content, title) of each thread's last turns, newest thread first."""
    ranked = (
        select(
            ChatHistory.conversation_id.label("conversation_id"),
            ChatHistory.role.label("role"),
            ChatHistory.content.label("content"),
            Conversation.title.label("title"),
            Conversation.updated_at.label("updated_at"),
            func.row_number()
            .over(
                partition_by=ChatHistory.conversation_id,
                order_by=(ChatHistory.created_at.desc(), ChatHistory.id.desc()),
            )
            .label("turn_rank"),
        )
        .join(Conversation, Conversation.id == ChatHistory.conversation_id)
        .where(*_mira_messages(user_id, exclude_conversation_id))
        .subquery()
    )
    rows = await db.execute(
        select(ranked.c.conversation_id, ranked.c.role, ranked.c.content, ranked.c.title)
        .where(ranked.c.turn_rank <= per_thread)
        .order_by(ranked.c.updated_at.desc(), ranked.c.conversation_id.desc(), ranked.c.turn_rank.desc())
    )
    return [tuple(row) for row in rows.all()]


async def message_count(db: AsyncSession, user_id: int, exclude_conversation_id: int | None = None) -> int:
    count = await db.scalar(
        select(func.count(ChatHistory.id))
        .join(Conversation, Conversation.id == ChatHistory.conversation_id)
        .where(*_mira_messages(user_id, exclude_conversation_id))
    )
    return int(count or 0)


async def learner_message_times(db: AsyncSession, user_id: int, since: datetime) -> list[datetime]:
    """When the learner said or typed something to Mira (Einfach Reden), since a moment."""
    rows = await db.scalars(
        select(ChatHistory.created_at)
        .join(Conversation, Conversation.id == ChatHistory.conversation_id)
        .where(*_mira_messages(user_id, None), ChatHistory.role == "user", ChatHistory.created_at >= since)
    )
    return list(rows.all())
