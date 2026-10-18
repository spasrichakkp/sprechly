"""What admins do: invites, the account list, deactivating accounts, passwords."""

from datetime import timedelta
from urllib.parse import quote

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import utc_now
from app.core.config import settings
from app.core.errors import ConflictError, NotFoundError, UnauthorizedError
from app.models.auth import Invite, UserRole
from app.models.user import User
from app.repositories import accounts
from app.schemas.auth import AccountSummary, CreatedInvite, InviteCreate, InviteResponse
from app.services.auth.credentials import (
    digest,
    hash_password,
    new_invite_code,
    normalize_invite_code,
    verify_password,
)
from app.services.auth.registration import check_password


def invite_link(code: str, base_url: str | None = None) -> str:
    return f"{(base_url or settings.PUBLIC_BASE_URL).rstrip('/')}/login?invite={quote(code)}"


def _invite_response(invite: Invite, used_by: list[str]) -> InviteResponse:
    return InviteResponse(
        id=invite.id,
        code_hint=invite.code_hint,
        note=invite.note,
        status=invite.status(utc_now()),
        created_at=invite.created_at,
        expires_at=invite.expires_at,
        max_uses=invite.max_uses,
        use_count=invite.use_count,
        used_by=used_by,
    )


async def create_invite(
    db: AsyncSession, data: InviteCreate, created_by: int | None, base_url: str | None = None
) -> CreatedInvite:
    code = new_invite_code()
    days = data.expires_in_days or settings.INVITE_DEFAULT_DAYS
    invite = accounts.add_invite(
        db,
        Invite(
            code_hash=digest(normalize_invite_code(code)),
            code_hint=code[:4],
            note=(data.note or "").strip() or None,
            created_by_id=created_by,
            created_at=utc_now(),
            expires_at=utc_now() + timedelta(days=days),
            max_uses=data.max_uses,
            use_count=0,
        ),
    )
    await db.commit()
    return CreatedInvite(**_invite_response(invite, []).model_dump(), code=code, link=invite_link(code, base_url))


async def list_invites(db: AsyncSession) -> list[InviteResponse]:
    invites = await accounts.list_invites(db)
    used_by = await accounts.usernames_by_invite(db, [invite.id for invite in invites])
    return [_invite_response(invite, used_by.get(invite.id, [])) for invite in invites]


async def revoke_invite(db: AsyncSession, invite_id: int) -> InviteResponse:
    invite = await accounts.get_invite(db, invite_id)
    if invite is None:
        raise NotFoundError("Einladung nicht gefunden.")
    if invite.revoked_at is None:
        invite.revoked_at = utc_now()
        await db.commit()
    used_by = await accounts.usernames_by_invite(db, [invite.id])
    return _invite_response(invite, used_by.get(invite.id, []))


def account_summary(user: User) -> AccountSummary:
    return AccountSummary(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        role=UserRole(user.role) if user.role in UserRole else UserRole.USER,
        is_active=user.is_active,
        created_at=user.created_at,
        last_login=user.last_login,
    )


async def list_accounts(db: AsyncSession) -> list[AccountSummary]:
    return [account_summary(user) for user in await accounts.list_users(db)]


async def set_account_active(db: AsyncSession, admin: User, user_id: int, active: bool) -> AccountSummary:
    """Deactivating an account logs it out everywhere; an admin cannot lock themselves out."""
    user = await accounts.get_user(db, user_id)
    if user is None:
        raise NotFoundError("Konto nicht gefunden.")
    if user.id == admin.id and not active:
        raise ConflictError("Du kannst dein eigenes Konto nicht deaktivieren.")
    user.is_active = active
    if not active:
        await accounts.delete_user_sessions(db, user.id)
    await db.commit()
    return account_summary(user)


async def change_password(db: AsyncSession, user: User, current: str, new: str, keep_token: str | None) -> None:
    """The learner's own password; every other login of theirs ends."""
    if not await verify_password(current, user.hashed_password):
        raise UnauthorizedError("Das aktuelle Passwort ist falsch.")
    check_password(new, user.username)
    user.hashed_password = await hash_password(new)
    await accounts.delete_user_sessions(db, user.id, digest(keep_token) if keep_token else None)
    await db.commit()


async def set_password(db: AsyncSession, username: str, password: str, *, make_admin: bool = False) -> User:
    """Command line: set a password (and optionally the admin role), ending the account's sessions."""
    user = await accounts.user_by_username(db, username.strip())
    if user is None:
        raise NotFoundError(f"Kein Konto mit dem Benutzernamen {username!r}.")
    check_password(password, user.username.lower())
    user.hashed_password = await hash_password(password)
    user.is_active = True
    if make_admin:
        user.role = UserRole.ADMIN.value
    await accounts.delete_user_sessions(db, user.id)
    await db.commit()
    return user

