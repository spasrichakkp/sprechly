"""Invite-only accounts: login, registration, admin tasks and the login guard on every route."""

import re
from datetime import timedelta

import pytest
from fastapi import WebSocketException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import async_sessionmaker
from starlette.websockets import WebSocket

from app.api import live_access
from app.api.session_cookie import SESSION_COOKIE
from app.core.clock import utc_now
from app.main import app
from app.models.auth import AuthSession, Invite, UserRole
from app.services.auth.credentials import (
    digest,
    hash_password_sync,
    normalize_invite_code,
    verify_password_sync,
)
from app.services.auth.registration import create_account
from app.services.auth.throttle import FailureLimiter

ADMIN_PASSWORD = "admin-passwort-123"
LEARNER_PASSWORD = "lerner-passwort-456"


async def _admin(db_session):
    return await create_account(
        db_session,
        username="lehrerin",
        display_name="Lehrerin",
        native_language="en",
        password=ADMIN_PASSWORD,
        role=UserRole.ADMIN,
    )


async def _login(client, username: str, password: str):
    return await client.post("/api/auth/login", json={"username": username, "password": password})


async def _invite_code(client, **options) -> str:
    response = await client.post("/api/auth/invites", json=options)
    assert response.status_code == 201, response.text
    return response.json()["code"]


def _registration(code: str, username: str = "aylin") -> dict[str, str]:
    return {
        "invite_code": code,
        "username": username,
        "display_name": "Aylin",
        "native_language": "tr",
        "password": LEARNER_PASSWORD,
    }


def test_password_hashes_verify_and_reject():
    stored = hash_password_sync("ein langes Passwort")
    assert stored.startswith("scrypt$")
    assert verify_password_sync("ein langes Passwort", stored)
    assert not verify_password_sync("ein anderes Passwort", stored)
    # The pre-login placeholder and malformed values never verify.
    assert not verify_password_sync("local_secure_hash", "local_secure_hash")
    assert not verify_password_sync("x", "!")
    assert normalize_invite_code(" abcd efgh-jkmn ") == "ABCDEFGHJKMN"


def test_failure_limiter_blocks_then_forgets():
    now = [0.0]
    limiter = FailureLimiter(2, 60, clock=lambda: now[0])
    limiter.failed("ip|name")
    limiter.failed("ip|name")
    with pytest.raises(Exception) as blocked:
        limiter.check("ip|name")
    assert blocked.value.status_code == 429
    now[0] = 61
    limiter.check("ip|name")


@pytest.mark.asyncio
async def test_every_private_route_needs_a_login(anon_client):
    public = {"/api/auth/login", "/api/auth/register", "/api/auth/logout", "/api/auth/registration-options"}
    checked = 0
    for path, operations in app.openapi()["paths"].items():
        if not path.startswith("/api/") or path in public:
            continue
        concrete = re.sub(r"\{[^}]+\}", "1", path)
        for method in operations:
            response = await anon_client.request(method.upper(), concrete, json={})
            assert response.status_code == 401, f"{method} {path} answered {response.status_code}"
            checked += 1
    assert checked > 40


@pytest.mark.asyncio
async def test_visitors_get_the_public_site_instead_of_the_app(anon_client):
    response = await anon_client.get("/")
    assert response.status_code == 200
    assert 'class="site"' in response.text and 'class="app-shell"' not in response.text
    for path in ("/about", "/faq"):
        page = await anon_client.get(path)
        assert page.status_code == 200, path
        assert 'class="site"' in page.text and 'aria-current="page"' in page.text
        assert "Content-Security-Policy" in page.headers and page.headers["Cache-Control"] == "no-cache"
    login_page = await anon_client.get("/login")
    assert login_page.status_code == 200
    assert 'id="login-form"' in login_page.text
    assert (await anon_client.get("/health")).status_code == 200


@pytest.mark.asyncio
async def test_invite_registration_login_and_logout(anon_client, db_session):
    await _admin(db_session)
    response = await _login(anon_client, "Lehrerin", ADMIN_PASSWORD)  # names are case-insensitive
    assert response.status_code == 200
    assert response.json()["is_admin"] is True
    cookie = response.headers["set-cookie"]
    assert f"{SESSION_COOKIE}=" in cookie and "HttpOnly" in cookie and "SameSite=lax" in cookie

    created = (await anon_client.post("/api/auth/invites", json={"note": "Aylin", "expires_in_days": 3})).json()
    assert created["link"] == f"http://test/login?invite={created['code']}"
    assert created["status"] == "active"
    stored = await db_session.scalar(select(Invite).where(Invite.id == created["id"]))
    assert stored.code_hash == digest(normalize_invite_code(created["code"]))  # the code itself is not stored
    await anon_client.post("/api/auth/logout")
    assert (await anon_client.get("/api/auth/me")).status_code == 401

    # A bad form does not use up the invite.
    weak = {**_registration(created["code"]), "password": "kurz"}
    assert (await anon_client.post("/api/auth/register", json=weak)).status_code == 422

    registered = await anon_client.post("/api/auth/register", json=_registration(created["code"].lower()))
    assert registered.status_code == 201, registered.text
    me = (await anon_client.get("/api/auth/me")).json()
    assert me["username"] == "aylin" and me["is_admin"] is False
    profile = (await anon_client.get("/api/mira/profile")).json()
    assert profile["display_name"] == "Aylin" and profile["native_language"] == "tr"
    app_page = await anon_client.get("/")
    assert app_page.status_code == 200 and 'class="app-shell"' in app_page.text
    assert (await anon_client.get("/login")).status_code == 303

    # Single use: the second person is turned away, also after logging out.
    await anon_client.post("/api/auth/logout")
    again = await anon_client.post("/api/auth/register", json=_registration(created["code"], "zweite"))
    assert again.status_code == 422
    assert "ungültig" in again.json()["detail"]

    assert (await _login(anon_client, "aylin", "falsches-passwort")).status_code == 401
    assert (await _login(anon_client, "aylin", LEARNER_PASSWORD)).status_code == 200

    await _login(anon_client, "lehrerin", ADMIN_PASSWORD)
    invites = (await anon_client.get("/api/auth/invites")).json()
    assert invites[0]["status"] == "used_up" and invites[0]["used_by"] == ["aylin"]


@pytest.mark.asyncio
async def test_expired_revoked_and_unknown_invites_are_refused(anon_client, db_session):
    await _admin(db_session)
    await _login(anon_client, "lehrerin", ADMIN_PASSWORD)
    expired = await _invite_code(anon_client)
    revoked = await _invite_code(anon_client, max_uses=5)
    await db_session.execute(
        update(Invite).where(Invite.code_hint == expired[:4]).values(expires_at=utc_now() - timedelta(minutes=1))
    )
    await db_session.commit()
    revoked_id = next(row["id"] for row in (await anon_client.get("/api/auth/invites")).json() if row["max_uses"] == 5)
    assert (await anon_client.post(f"/api/auth/invites/{revoked_id}/revoke")).json()["status"] == "revoked"
    await anon_client.post("/api/auth/logout")

    for code in (expired, revoked, "AAAA-BBBB-CCCC"):
        response = await anon_client.post("/api/auth/register", json=_registration(code))
        assert response.status_code == 422, code


@pytest.mark.asyncio
async def test_username_taken_and_login_throttle(anon_client, db_session):
    await _admin(db_session)
    await _login(anon_client, "lehrerin", ADMIN_PASSWORD)
    code = await _invite_code(anon_client, max_uses=2)
    await anon_client.post("/api/auth/logout")
    taken = await anon_client.post("/api/auth/register", json=_registration(code, "Lehrerin"))
    assert taken.status_code == 409

    for _ in range(5):
        assert (await _login(anon_client, "lehrerin", "falsch-falsch")).status_code == 401
    blocked = await _login(anon_client, "lehrerin", ADMIN_PASSWORD)
    assert blocked.status_code == 429


@pytest.mark.asyncio
async def test_admin_routes_need_the_admin_role(anon_client, db_session):
    await _admin(db_session)
    await _login(anon_client, "lehrerin", ADMIN_PASSWORD)
    code = await _invite_code(anon_client)
    await anon_client.post("/api/auth/logout")
    await anon_client.post("/api/auth/register", json=_registration(code))
    assert (await anon_client.get("/api/auth/invites")).status_code == 403
    assert (await anon_client.post("/api/auth/invites", json={})).status_code == 403
    assert (await anon_client.get("/api/auth/accounts")).status_code == 403


@pytest.mark.asyncio
async def test_deactivating_an_account_ends_its_logins(anon_client, db_session):
    admin = await _admin(db_session)
    await _login(anon_client, "lehrerin", ADMIN_PASSWORD)
    code = await _invite_code(anon_client)
    await anon_client.post("/api/auth/logout")
    learner_id = (await anon_client.post("/api/auth/register", json=_registration(code))).json()["id"]
    learner_cookie = anon_client.cookies.get(SESSION_COOKIE)

    await _login(anon_client, "lehrerin", ADMIN_PASSWORD)
    assert (await anon_client.patch(f"/api/auth/accounts/{admin.id}", json={"is_active": False})).status_code == 409
    response = await anon_client.patch(f"/api/auth/accounts/{learner_id}", json={"is_active": False})
    assert response.json()["is_active"] is False
    assert await db_session.scalar(select(AuthSession).where(AuthSession.user_id == learner_id)) is None

    anon_client.cookies.set(SESSION_COOKIE, learner_cookie)
    assert (await anon_client.get("/api/auth/me")).status_code == 401
    assert (await _login(anon_client, "aylin", LEARNER_PASSWORD)).status_code == 403


@pytest.mark.asyncio
async def test_password_change_ends_other_logins(anon_client, db_session):
    await _admin(db_session)
    await _login(anon_client, "lehrerin", ADMIN_PASSWORD)
    first = anon_client.cookies.get(SESSION_COOKIE)
    await _login(anon_client, "lehrerin", ADMIN_PASSWORD)
    wrong = await anon_client.post(
        "/api/auth/password", json={"current_password": "falsch", "new_password": "ganz-neues-passwort"}
    )
    assert wrong.status_code == 401
    changed = await anon_client.post(
        "/api/auth/password", json={"current_password": ADMIN_PASSWORD, "new_password": "ganz-neues-passwort"}
    )
    assert changed.status_code == 204
    assert (await anon_client.get("/api/auth/me")).status_code == 200  # this login stays
    anon_client.cookies.set(SESSION_COOKIE, first)
    assert (await anon_client.get("/api/auth/me")).status_code == 401


@pytest.mark.asyncio
async def test_learners_never_see_each_others_data(anon_client, db_session):
    await _admin(db_session)
    await _login(anon_client, "lehrerin", ADMIN_PASSWORD)
    code = await _invite_code(anon_client)
    turn = await anon_client.post("/api/mira/turn", json={"user_text": "Ich wohne in Berlin.", "scenario": "flat_hunting"})
    assert turn.status_code == 200
    thread = turn.json()["conversation_id"]
    assert [row["id"] for row in (await anon_client.get("/api/mira/conversations")).json()] == [thread]
    await anon_client.post("/api/auth/logout")

    await anon_client.post("/api/auth/register", json=_registration(code))
    assert (await anon_client.get("/api/mira/conversations")).json() == []
    assert (await anon_client.get(f"/api/mira/conversations/{thread}")).status_code == 404
    export = (await anon_client.get("/api/mira/export")).json()
    assert export["learner"]["display_name"] == "Aylin"


@pytest.mark.asyncio
async def test_cross_site_writes_are_refused(anon_client, db_session):
    await _admin(db_session)
    response = await anon_client.post(
        "/api/auth/login",
        json={"username": "lehrerin", "password": ADMIN_PASSWORD},
        headers={"origin": "https://evil.example"},
    )
    assert response.status_code == 403
    same_site = await anon_client.post(
        "/api/auth/login",
        json={"username": "lehrerin", "password": ADMIN_PASSWORD},
        headers={"origin": "http://test"},
    )
    assert same_site.status_code == 200


def _socket(cookie: str | None, origin: str | None) -> WebSocket:
    headers = [(b"host", b"localhost:8000")]
    if origin:
        headers.append((b"origin", origin.encode()))
    if cookie:
        headers.append((b"cookie", f"{SESSION_COOKIE}={cookie}".encode()))
    scope = {"type": "websocket", "scheme": "ws", "path": "/api/mira/live/pipecat", "headers": headers}
    return WebSocket(scope, receive=None, send=None)


@pytest.mark.asyncio
async def test_live_sockets_need_a_login_from_this_app(anon_client, db_session, test_engine, monkeypatch):
    monkeypatch.setattr(live_access, "AsyncSessionLocal", async_sessionmaker(test_engine, expire_on_commit=False))
    admin = await _admin(db_session)
    await _login(anon_client, "lehrerin", ADMIN_PASSWORD)
    token = anon_client.cookies.get(SESSION_COOKIE)

    assert await live_access.call_learner_id(_socket(token, "http://localhost:8000")) == admin.id
    for cookie, origin in ((None, "http://localhost:8000"), (token, "https://evil.example"), (token, None)):
        with pytest.raises(WebSocketException):
            await live_access.call_learner_id(_socket(cookie, origin))
