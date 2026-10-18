"""Accounts: users by name, login sessions and invites (``users``, ``auth_sessions``, ``invites``)."""

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auth import AuthSession, Invite, UserRole
from app.models.user import User


async def get_user(db: AsyncSession, user_id: int) -> User | None:
    return await db.get(User, user_id)


async def user_by_username(db: AsyncSession, username: str) -> User | None:
    return await db.scalar(select(User).where(func.lower(User.username) == username.lower()))


async def list_users(db: AsyncSession) -> Sequence[User]:
    return (await db.scalars(select(User).order_by(User.created_at))).all()


async def admin_count(db: AsyncSession) -> int:
    return int(
        await db.scalar(
            select(func.count()).select_from(User).where(User.role == UserRole.ADMIN.value, User.is_active.is_(True))
        )
        or 0
    )


# Sessions


def add_session(db: AsyncSession, user_id: int, token_hash: str, expires_at: datetime) -> None:
    db.add(AuthSession(user_id=user_id, token_hash=token_hash, expires_at=expires_at))


async def user_for_session(db: AsyncSession, token_hash: str, now: datetime) -> User | None:
    """The active user of an unexpired session."""
    return await db.scalar(
        select(User)
        .join(AuthSession, AuthSession.user_id == User.id)
        .where(AuthSession.token_hash == token_hash, AuthSession.expires_at > now, User.is_active.is_(True))
    )


async def delete_session(db: AsyncSession, token_hash: str) -> None:
    await db.execute(delete(AuthSession).where(AuthSession.token_hash == token_hash))


async def delete_user_sessions(db: AsyncSession, user_id: int, keep_token_hash: str | None = None) -> None:
    stmt = delete(AuthSession).where(AuthSession.user_id == user_id)
    if keep_token_hash:
        stmt = stmt.where(AuthSession.token_hash != keep_token_hash)
    await db.execute(stmt)


async def delete_expired_sessions(db: AsyncSession, now: datetime) -> None:
    await db.execute(delete(AuthSession).where(AuthSession.expires_at <= now))


# Invites


def add_invite(db: AsyncSession, invite: Invite) -> Invite:
    db.add(invite)
    return invite


async def list_invites(db: AsyncSession) -> Sequence[Invite]:
    return (await db.scalars(select(Invite).order_by(Invite.created_at.desc(), Invite.id.desc()))).all()


async def get_invite(db: AsyncSession, invite_id: int) -> Invite | None:
    return await db.get(Invite, invite_id)


async def claim_invite(db: AsyncSession, code_hash: str, now: datetime) -> int | None:
    """Use one registration of a valid invite; its id, or None when the code is unknown or spent.

    A single conditional UPDATE, so two people racing for the last use cannot both get it.
    """
    result = await db.execute(
        update(Invite)
        .where(
            Invite.code_hash == code_hash,
            Invite.revoked_at.is_(None),
            Invite.use_count < Invite.max_uses,
            or_(Invite.expires_at.is_(None), Invite.expires_at > now),
        )
        .values(use_count=Invite.use_count + 1)
        .returning(Invite.id)
    )
    return result.scalar_one_or_none()


async def usernames_by_invite(db: AsyncSession, invite_ids: Sequence[int]) -> dict[int, list[str]]:
    if not invite_ids:
        return {}
    rows = await db.execute(
        select(User.invite_id, User.username).where(User.invite_id.in_(list(invite_ids))).order_by(User.created_at)
    )
    used: dict[int, list[str]] = {}
    for invite_id, username in rows.all():
        used.setdefault(invite_id, []).append(username)
    return used
