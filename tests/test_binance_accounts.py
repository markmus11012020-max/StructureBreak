from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from structurebreak_api import binance_routes
from structurebreak_api.db import get_session
from structurebreak_api.main import app
from structurebreak_api.models import Base, ExchangeAccount


class FakeBinanceClient:
    can_trade = True

    def __init__(self, *args, **kwargs) -> None:
        pass

    async def ping(self) -> dict:
        return {}

    async def account(self) -> dict:
        return {"canTrade": self.can_trade, "canWithdraw": False}

    async def close(self) -> None:
        pass


@pytest.fixture
async def env() -> AsyncIterator[tuple[AsyncClient, async_sessionmaker[AsyncSession]]]:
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
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, factory
    app.dependency_overrides.clear()
    await engine.dispose()


async def test_connect_list_and_disconnect(env, monkeypatch) -> None:
    client, factory = env
    monkeypatch.setattr(binance_routes, "BinanceFuturesClient", FakeBinanceClient)

    register = await client.post(
        "/api/v1/auth/register",
        json={"email": "keys@example.com", "password": "secret123"},
    )
    assert register.status_code == 200

    test = await client.post(
        "/api/v1/accounts/binance/test",
        json={
            "api_key": "test-api-key-1234",
            "api_secret": "test-api-secret-5678",
            "testnet": True,
        },
    )
    assert test.status_code == 200
    assert test.json()["can_trade"] is True

    saved = await client.post(
        "/api/v1/accounts/binance",
        json={
            "api_key": "test-api-key-1234",
            "api_secret": "test-api-secret-5678",
            "testnet": True,
        },
    )
    assert saved.status_code == 200
    account_id = saved.json()["id"]
    assert "test-api-secret" not in saved.text

    listed = await client.get("/api/v1/accounts/binance")
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert "test-api-secret" not in listed.text

    async with factory() as session:
        row = await session.scalar(select(ExchangeAccount))
        assert row is not None
        assert row.api_secret_encrypted != "test-api-secret-5678"
        assert row.api_key_encrypted != "test-api-key-1234"

    removed = await client.delete(f"/api/v1/accounts/binance/{account_id}")
    assert removed.status_code == 200
    after = await client.get("/api/v1/accounts/binance")
    assert after.json() == []


async def test_live_and_testnet_accounts_coexist(env, monkeypatch) -> None:
    client, _ = env
    monkeypatch.setattr(binance_routes, "BinanceFuturesClient", FakeBinanceClient)
    register = await client.post(
        "/api/v1/auth/register",
        json={"email": "both@example.com", "password": "secret123"},
    )
    assert register.status_code == 200

    for testnet in (True, False):
        saved = await client.post(
            "/api/v1/accounts/binance",
            json={
                "api_key": f"key-{testnet}-1234",
                "api_secret": f"secret-{testnet}-5678",
                "testnet": testnet,
                "label": "main",
            },
        )
        assert saved.status_code == 200

    listed = await client.get("/api/v1/accounts/binance")
    assert listed.status_code == 200
    assert len(listed.json()) == 2
    assert {item["testnet"] for item in listed.json()} == {True, False}


async def test_reject_key_without_trade_permission(env, monkeypatch) -> None:
    client, _ = env
    monkeypatch.setattr(
        binance_routes,
        "BinanceFuturesClient",
        type("NoTrade", (FakeBinanceClient,), {"can_trade": False}),
    )
    await client.post(
        "/api/v1/auth/register",
        json={"email": "notrade@example.com", "password": "secret123"},
    )
    result = await client.post(
        "/api/v1/accounts/binance",
        json={
            "api_key": "test-api-key-1234",
            "api_secret": "test-api-secret-5678",
            "testnet": True,
        },
    )
    assert result.status_code == 400
    assert "cannot trade" in result.json()["detail"]
