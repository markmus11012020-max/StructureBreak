from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from structurebreak_api import auth as auth_module
from structurebreak_api.db import get_session
from structurebreak_api.main import app
from structurebreak_api.models import Base


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async def override_session() -> AsyncIterator[AsyncSession]:
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client
    app.dependency_overrides.clear()
    await engine.dispose()


async def test_paper_lifecycle(client: AsyncClient) -> None:
    register = await client.post(
        "/api/v1/auth/register",
        json={"email": "paper@example.com", "password": "secret123"},
    )
    assert register.status_code == 200

    state = await client.get("/api/v1/paper/state")
    assert state.status_code == 200
    body = state.json()
    assert body["account"]["equity"] == 10_000
    assert body["account"]["is_running"] is False
    assert body["positions"] == []

    started = await client.post("/api/v1/paper/start")
    assert started.status_code == 200
    assert started.json()["account"]["is_running"] is True

    settings = await client.post(
        "/api/v1/paper/settings",
        json={"risk_pct": 3, "leverage": 12, "rr": 3},
    )
    assert settings.status_code == 200
    assert settings.json()["account"]["risk_pct"] == 3
    assert settings.json()["account"]["leverage"] == 12
    assert settings.json()["account"]["rr"] == 3

    invalid = await client.post("/api/v1/paper/settings", json={"leverage": 30})
    assert invalid.status_code in {400, 422}

    risk = await client.get("/api/v1/risk")
    assert risk.status_code == 200
    assert risk.json()["equity"] == 10_000

    stopped = await client.post("/api/v1/paper/stop")
    assert stopped.status_code == 200
    assert stopped.json()["account"]["is_running"] is False

    switch = await client.post(
        "/api/v1/kill-switch",
        json={"scope": "pause_new_entries", "confirm": False},
    )
    assert switch.status_code == 200
    assert switch.json()["status"] == "accepted"


async def test_data_download_validation(client: AsyncClient) -> None:
    register = await client.post(
        "/api/v1/auth/register",
        json={"email": "data@example.com", "password": "secret123"},
    )
    assert register.status_code == 200

    bad_symbol = await client.post(
        "/api/v1/data/download",
        json={"symbol": "ETHUSDT", "timeframe": "1h", "start": "2024-01", "end": "2024-03"},
    )
    assert bad_symbol.status_code == 400

    bad_range = await client.post(
        "/api/v1/data/download",
        json={"symbol": "BTCUSDT", "timeframe": "1h", "start": "2025-01", "end": "2024-01"},
    )
    assert bad_range.status_code == 400


async def test_bot_token_auth_and_paper_approvals(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    register = await client.post(
        "/api/v1/auth/register",
        json={"email": "bot@example.com", "password": "secret123"},
    )
    assert register.status_code == 200

    monkeypatch.setattr(auth_module.settings, "bot_api_token", "test-bot-token")
    bot_headers = {"X-Bot-Token": "test-bot-token"}
    state = await client.get("/api/v1/paper/state", headers=bot_headers)
    assert state.status_code == 200
    assert state.json()["account"]["equity"] == 10_000

    approvals = await client.get("/api/v1/paper/approvals", headers=bot_headers)
    assert approvals.status_code == 200
    assert approvals.json() == []

    client.cookies.clear()
    wrong = await client.get(
        "/api/v1/paper/approvals", headers={"X-Bot-Token": "wrong-token"}
    )
    assert wrong.status_code == 401
