"""Login, invite-only registration, invites and accounts (admin)."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.auth import InviteStatus, UserRole
from app.schemas.learner import LanguageOption


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=256)


class RegisterRequest(BaseModel):
    invite_code: str = Field(min_length=1, max_length=40)
    username: str = Field(min_length=1, max_length=50)
    display_name: str = Field(min_length=1, max_length=100)
    native_language: str = Field(min_length=2, max_length=10)
    password: str = Field(min_length=1, max_length=256)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


class AccountResponse(BaseModel):
    id: int
    username: str
    display_name: str
    role: UserRole
    is_admin: bool
    # Whether this account has saved its own OpenRouter key (Mira's model features need it).
    openrouter_key_configured: bool = False


class OpenRouterKeyUpdate(BaseModel):
    api_key: str = Field(min_length=1, max_length=256)


class OpenRouterKeyResponse(BaseModel):
    """Never the key itself: only whether one is saved and its last four characters."""

    configured: bool
    hint: str | None = None


class RegistrationOptions(BaseModel):
    """What the registration form needs before anyone is logged in."""

    native_language_options: list[LanguageOption]
    min_password_length: int


class InviteCreate(BaseModel):
    note: str | None = Field(default=None, max_length=120)
    max_uses: int = Field(default=1, ge=1, le=100)
    expires_in_days: int | None = Field(default=None, ge=1, le=365)


class InviteResponse(BaseModel):
    id: int
    code_hint: str
    note: str | None
    status: InviteStatus
    created_at: datetime
    expires_at: datetime | None
    max_uses: int
    use_count: int
    used_by: list[str] = []


class CreatedInvite(InviteResponse):
    """Returned once, when the invite is made: the only time the full code is shown."""

    code: str
    link: str


class AccountSummary(BaseModel):
    id: int
    username: str
    display_name: str
    role: UserRole
    is_active: bool
    created_at: datetime
    last_login: datetime | None


class AccountUpdate(BaseModel):
    is_active: bool
