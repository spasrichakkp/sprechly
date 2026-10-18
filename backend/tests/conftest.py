import os

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-ci-32b"
os.environ["RATE_LIMIT_ENABLED"] = "false"

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.database import Base, get_db
from app.main import app


def _set_sqlite_pragma(dbapi_connection, connection_record):
    """Enable foreign key support on SQLite connections."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.close()


@pytest.fixture(scope="session")
def test_engine():
    engine = create_async_engine(os.environ["DATABASE_URL"], echo=False)
    event.listen(engine.sync_engine, "connect", _set_sqlite_pragma)
    return engine


@pytest_asyncio.fixture(autouse=True)
async def setup_db(test_engine):
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


TEST_OPENROUTER_KEY = "sk-or-v1-pytest-learner-key-0000"


@pytest.fixture(autouse=True)
def no_llm_calls_with_the_developers_keys(monkeypatch):
    """Tests never call a model with the settings from the developer's .env.

    OpenRouter keys belong to accounts (none by default), so replies come from the
    deterministic engine unless a test uses ``learner_openrouter_key`` and fakes the
    HTTP call itself (AGENTS.md: tests must not depend on .env).
    """
    from app.core.config import settings

    monkeypatch.setattr(settings, "LLM_PROVIDER", "deterministic")


@pytest_asyncio.fixture
async def db_session(test_engine, setup_db):
    TestSessionLocal = async_sessionmaker(test_engine, expire_on_commit=False)
    async with TestSessionLocal() as session:
        yield session


@pytest_asyncio.fixture
async def client(db_session):
    """The API as the logged-in default learner (``get_or_create_learner``: Sahil / Punjabi)."""
    from app.api.deps import optional_learner
    from app.repositories.learners import get_or_create_learner

    async def override_get_db():
        yield db_session

    async def logged_in_learner():
        return await get_or_create_learner(db_session)

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[optional_learner] = logged_in_learner

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def anon_client(db_session):
    """The API without a login; log in or register through ``/api/auth`` (the cookie is kept)."""
    from app.services.auth.throttle import invite_failures, login_failures

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    login_failures._failures.clear()
    invite_failures._failures.clear()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def learner_openrouter_key(db_session):
    """The default learner has saved an OpenRouter key; tests still fake every HTTP call."""
    from app.core.secrets import encrypt_secret
    from app.repositories.learners import get_or_create_learner

    user = await get_or_create_learner(db_session)
    user.openrouter_key_encrypted = encrypt_secret(TEST_OPENROUTER_KEY)
    await db_session.commit()
    return TEST_OPENROUTER_KEY
