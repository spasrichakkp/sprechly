"""Login, logout, invite-only registration, the learner's account and admin tasks."""

from fastapi import APIRouter, Request, Response

from app.api.deps import CurrentAdmin, CurrentLearner, DbSession
from app.api.session_cookie import clear_session_cookie, session_token, set_session_cookie
from app.models.auth import UserRole
from app.models.user import User
from app.schemas.auth import (
    AccountResponse,
    AccountSummary,
    AccountUpdate,
    CreatedInvite,
    InviteCreate,
    InviteResponse,
    LoginRequest,
    OpenRouterKeyResponse,
    OpenRouterKeyUpdate,
    PasswordChange,
    RegisterRequest,
    RegistrationOptions,
)
from app.services.auth import admin
from app.services.auth.registration import MIN_PASSWORD_LENGTH, register
from app.services.auth.sessions import log_in, log_out
from app.services.learner.api_keys import (
    OpenRouterKeyStatus,
    key_status,
    remove_openrouter_key,
    save_openrouter_key,
)
from app.services.learner.profile import NATIVE_LANGUAGE_OPTIONS

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _account(user: User) -> AccountResponse:
    role = UserRole.ADMIN if user.role == UserRole.ADMIN.value else UserRole.USER
    return AccountResponse(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        role=role,
        is_admin=role is UserRole.ADMIN,
        openrouter_key_configured=key_status(user).configured,
    )


def _key_response(status: OpenRouterKeyStatus) -> OpenRouterKeyResponse:
    return OpenRouterKeyResponse(configured=status.configured, hint=status.hint)


@router.get("/registration-options", response_model=RegistrationOptions)
async def registration_options() -> RegistrationOptions:
    return RegistrationOptions(
        native_language_options=list(NATIVE_LANGUAGE_OPTIONS), min_password_length=MIN_PASSWORD_LENGTH
    )


@router.post("/login", response_model=AccountResponse)
async def login(data: LoginRequest, request: Request, response: Response, db: DbSession) -> AccountResponse:
    result = await log_in(db, data.username, data.password, _client(request))
    set_session_cookie(response, request, result.token, result.max_age_secs)
    return _account(result.user)


@router.post("/register", response_model=AccountResponse, status_code=201)
async def register_account(
    data: RegisterRequest, request: Request, response: Response, db: DbSession
) -> AccountResponse:
    result = await register(db, data, _client(request))
    set_session_cookie(response, request, result.token, result.max_age_secs)
    return _account(result.user)


@router.post("/logout", status_code=204)
async def logout(request: Request, db: DbSession) -> Response:
    await log_out(db, session_token(request))
    response = Response(status_code=204)
    clear_session_cookie(response)
    return response


@router.get("/me", response_model=AccountResponse)
async def me(learner: CurrentLearner) -> AccountResponse:
    return _account(learner)


@router.post("/password", status_code=204)
async def change_password(data: PasswordChange, request: Request, learner: CurrentLearner, db: DbSession) -> Response:
    await admin.change_password(db, learner, data.current_password, data.new_password, session_token(request))
    return Response(status_code=204)


@router.get("/openrouter-key", response_model=OpenRouterKeyResponse)
async def openrouter_key_status(learner: CurrentLearner) -> OpenRouterKeyResponse:
    return _key_response(key_status(learner))


@router.put("/openrouter-key", response_model=OpenRouterKeyResponse)
async def store_openrouter_key(data: OpenRouterKeyUpdate, learner: CurrentLearner, db: DbSession) -> OpenRouterKeyResponse:
    return _key_response(await save_openrouter_key(db, learner, data.api_key))


@router.delete("/openrouter-key", response_model=OpenRouterKeyResponse)
async def delete_openrouter_key(learner: CurrentLearner, db: DbSession) -> OpenRouterKeyResponse:
    return _key_response(await remove_openrouter_key(db, learner))


# Admin


@router.get("/invites", response_model=list[InviteResponse])
async def list_invites(_admin: CurrentAdmin, db: DbSession) -> list[InviteResponse]:
    return await admin.list_invites(db)


@router.post("/invites", response_model=CreatedInvite, status_code=201)
async def create_invite(data: InviteCreate, request: Request, current: CurrentAdmin, db: DbSession) -> CreatedInvite:
    # The link uses the address the admin is on, so it works however Sprechly is reached.
    return await admin.create_invite(db, data, current.id, str(request.base_url))


@router.post("/invites/{invite_id}/revoke", response_model=InviteResponse)
async def revoke_invite(invite_id: int, _admin: CurrentAdmin, db: DbSession) -> InviteResponse:
    return await admin.revoke_invite(db, invite_id)


@router.get("/accounts", response_model=list[AccountSummary])
async def list_accounts(_admin: CurrentAdmin, db: DbSession) -> list[AccountSummary]:
    return await admin.list_accounts(db)


@router.patch("/accounts/{user_id}", response_model=AccountSummary)
async def update_account(user_id: int, data: AccountUpdate, current: CurrentAdmin, db: DbSession) -> AccountSummary:
    return await admin.set_account_active(db, current, user_id, data.is_active)
