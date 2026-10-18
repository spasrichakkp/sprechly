"""Einfach Reden threads: list, read, and save live transcript turns."""

from fastapi import APIRouter

from app.api.deps import CurrentLearner, DbSession, OwnedConversation
from app.core.errors import InvalidInputError
from app.schemas.conversations import (
    MiraConversationMessageRequest,
    MiraConversationMessages,
    MiraConversationSummary,
)
from app.services.conversations import (
    conversation_summaries,
    conversation_with_messages,
    record_message,
)

router = APIRouter(prefix="/api/mira", tags=["mira-conversations"])


@router.get("/conversations", response_model=list[MiraConversationSummary])
async def list_mira_conversations(db: DbSession, learner: CurrentLearner) -> list[MiraConversationSummary]:
    """Return all persistent Einfach Reden threads for the local learner."""
    return await conversation_summaries(db, learner.id)


@router.get("/conversations/{conversation_id}", response_model=MiraConversationMessages)
async def get_mira_conversation(db: DbSession, conversation: OwnedConversation) -> MiraConversationMessages:
    return await conversation_with_messages(db, conversation)


@router.post("/conversations/{conversation_id}/messages", status_code=201, response_model=None)
async def save_mira_conversation_message(
    data: MiraConversationMessageRequest, db: DbSession, conversation: OwnedConversation
) -> dict[str, bool]:
    """Persist final live-voice transcript turns without retaining audio."""
    content = data.content.strip()
    if not content:
        raise InvalidInputError("Message cannot be blank")
    record_message(db, conversation, data.role, content)
    await db.commit()
    return {"saved": True}
