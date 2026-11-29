"""Einfach Reden threads (typed and live): titles, summaries, transcript saves, history."""

import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import utc_now
from app.core.database import AsyncSessionLocal
from app.models.conversation import Conversation
from app.repositories import conversations as threads
from app.repositories.conversations import MIRA_SOURCES
from app.schemas.conversations import MiraConversationMessages, MiraConversationSummary

__all__ = ["MIRA_SOURCES", "PLACEHOLDER_TITLES"]

# Titles given before the learner has said anything; replaced by their first sentence.
PLACEHOLDER_TITLES = frozenset({"Gespräch mit Mira", "Gespräch mit Mira (LiveKit)"})

# Replies saved before corrections became written ones repeat one spoken template. A model
# that sees it in its context copies it whatever its instructions say.
_FEEDBACK_TEMPLATE = re.compile(r"\bDu könntest sagen\b", re.IGNORECASE)
_SENTENCE_BREAK = re.compile(r"(?:(?<=[.!?])|(?<=[.!?][“\"]))\s+")


def without_feedback_template(reply: str) -> str:
    """A saved reply as the model should see it again: a templated correction keeps only
    its closing question ("" when it has none). The stored transcript is never changed."""
    if not _FEEDBACK_TEMPLATE.search(reply):
        return reply
    closing = _SENTENCE_BREAK.split(reply.strip())[-1]
    return closing if closing.endswith("?") else ""


def conversation_title(text: str, fallback: str = "Gespräch mit Mira") -> str:
    """A thread's title: the learner's first sentence, shortened."""
    return " ".join(text.split())[:60].strip() or fallback


async def conversation_summaries(db: AsyncSession, user_id: int) -> list[MiraConversationSummary]:
    """Every thread with at least one message, newest first."""
    conversations = await threads.list_conversations(db, user_id)
    stats = await threads.thread_stats(db, user_id, (item.id for item in conversations))
    # A call that ended before anyone spoke is not a conversation worth listing.
    return [
        MiraConversationSummary(
            id=item.id,
            # Threads saved before titles were set still show what the learner said first.
            title=(
                conversation_title(stats[item.id].first_user_message or "", item.title)
                if item.title in PLACEHOLDER_TITLES
                else item.title
            ),
            source=item.source,
            created_at=item.created_at,
            updated_at=item.updated_at,
            message_count=stats[item.id].message_count,
            last_message=stats[item.id].last_message,
        )
        for item in conversations
        if item.id in stats
    ]


async def conversation_with_messages(db: AsyncSession, conversation: Conversation) -> MiraConversationMessages:
    messages = await threads.thread_messages(db, conversation.user_id, conversation.id)
    return MiraConversationMessages(
        id=conversation.id,
        title=conversation.title,
        source=conversation.source,
        messages=[
            {"role": item.role, "content": item.content, "created_at": item.created_at}
            for item in messages
        ],
    )


def record_message(db: AsyncSession, conversation: Conversation, role: str, content: str) -> None:
    """Add a turn; the learner's first sentence becomes the title of an untitled thread."""
    threads.add_message(db, conversation.user_id, conversation.id, role, content)
    if role == "user" and conversation.title in PLACEHOLDER_TITLES:
        conversation.title = conversation_title(content)
    conversation.updated_at = utc_now()


async def persist_mira_message(user_id: int, conversation_id: int, role: str, content: str) -> None:
    """Save a final live transcript turn in its own session; raw audio is never stored."""
    text = content.strip()
    if role not in {"user", "assistant"} or not text:
        return
    async with AsyncSessionLocal() as db:
        conversation = await threads.get_owned_conversation(db, user_id, conversation_id)
        if conversation is None:
            return
        threads.add_message(db, user_id, conversation_id, role, text[:8000])
        if role == "user" and conversation.title in PLACEHOLDER_TITLES:
            conversation.title = " ".join(text.split())[:60] or conversation.title
        conversation.updated_at = utc_now()
        await db.commit()


async def get_recent_thread_history(
    db: AsyncSession, user_id: int, conversation_id: int, limit: int = 24
) -> list[dict[str, str]]:
    """Load a thread's latest turns in chronological order for a model prompt."""
    rows = await threads.recent_turns(db, user_id, conversation_id, limit)
    history = [
        {
            "role": role if role in {"user", "assistant"} else "assistant",
            "content": content if role == "user" else without_feedback_template(content),
        }
        for role, content in reversed(rows)
        if isinstance(content, str)
    ]
    return [turn for turn in history if turn["content"].strip()]
