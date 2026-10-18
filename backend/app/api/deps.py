"""Request dependencies shared by the routers (FastAPI dependency injection).

``DbSession`` is the request's database session; ``CurrentLearner`` the logged-in
learner (from the session cookie, 401 without one; ``OptionalLearner`` gives None),
resolved once per request from the same session; ``CurrentAdmin`` additionally needs
the admin role (403). Tests override ``get_db`` and ``optional_learner``.
"""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.session_cookie import session_token
from app.core.database import get_db
from app.core.errors import ForbiddenError, NotFoundError, UnauthorizedError
from app.models.auth import UserRole
from app.models.conversation import Conversation
from app.models.mira import MiraTeacherConfig
from app.models.user import User
from app.repositories.conversations import get_owned_conversation
from app.repositories.learners import get_or_create_teacher_config
from app.services.auth.sessions import user_for_token

DbSession = Annotated[AsyncSession, Depends(get_db)]


async def optional_learner(request: Request, db: DbSession) -> User | None:
    """The learner logged in with the request's cookie, or None."""
    return await user_for_token(db, session_token(request))


OptionalLearner = Annotated[User | None, Depends(optional_learner)]


async def current_learner(learner: OptionalLearner) -> User:
    if learner is None:
        raise UnauthorizedError("Bitte melde dich an.")
    return learner


CurrentLearner = Annotated[User, Depends(current_learner)]


async def require_login(_learner: CurrentLearner) -> None:
    """Router-level guard for routers whose endpoints do not all take the learner."""


async def current_admin(learner: CurrentLearner) -> User:
    if learner.role != UserRole.ADMIN.value:
        raise ForbiddenError("Nur Admins dürfen das.")
    return learner


CurrentAdmin = Annotated[User, Depends(current_admin)]


async def teacher_config(db: DbSession, learner: CurrentLearner) -> MiraTeacherConfig:
    return await get_or_create_teacher_config(db, learner.id)


TeacherConfig = Annotated[MiraTeacherConfig, Depends(teacher_config)]


async def owned_conversation(conversation_id: int, db: DbSession, learner: CurrentLearner) -> Conversation:
    conversation = await get_owned_conversation(db, learner.id, conversation_id)
    if conversation is None:
        raise NotFoundError("Mira conversation not found")
    return conversation


OwnedConversation = Annotated[Conversation, Depends(owned_conversation)]
