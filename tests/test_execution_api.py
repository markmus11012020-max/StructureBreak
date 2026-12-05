from collections.abc import AsyncIterator

import pyotp
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from structurebreak_api import binance_routes
from structurebreak_api.db import get_session
from structurebreak_api.main import app
from structurebreak_api.models import Base


class FakeBinanceClient:
    can_trade = True

    def __init__(self, *args, **kwargs) -> None:
        pass

    async def ping(self) -> dict:
        return {}

    async def account(self) -> dict:
        return {
            "canTrade": True,
            "canWithdraw": False,
            "totalWalletBalance": "1000",
            "availableBalance": "900",
            "totalUnrealizedProfit": "0",
            "totalMarginBalance": "1000",
        }

    async def close(self) -> None:
        pass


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


async def test_execution_mode_requires_live_key_confirm_and_totp(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(binance_routes, "BinanceFuturesClient", FakeBinanceClient)
    register = await client.post(
        "/api/v1/auth/register",
        json={"email": "exec@example.com", "password": "secret123"},
    )
    assert register.status_code == 200

    state = await client.get("/api/v1/execution/state")
    assert state.status_code == 200
    assert state.json()["mode"] == "paper"
    assert state.json()["live_connected"] is False

    no_key = await client.post(
        "/api/v1/execution/mode",
        json={"mode": "live", "confirm": "LIVE"},
    )
    assert no_key.status_code == 400

    saved = await client.post(
        "/api/v1/accounts/binance",
        json={
            "api_key": "live-api-key-1234",
            "api_secret": "live-api-secret-5678",
            "testnet": False,
            "label": "live",
        },
    )
    assert saved.status_code == 200

    wrong_confirm = await client.post(
        "/api/v1/execution/mode",
        json={"mode": "live", "confirm": "live"},
    )
    assert wrong_confirm.status_code == 400

    setup = await client.post("/api/v1/auth/totp/setup")
    secret = setup.json()["secret"]
    enabled = await client.post(
        "/api/v1/auth/totp/enable", json={"code": pyotp.TOTP(secret).now()}
    )
    assert enabled.status_code == 200

    no_totp = await client.post(
        "/api/v1/execution/mode",
        json={"mode": "live", "confirm": "LIVE"},
    )
    assert no_totp.status_code == 400
    assert no_totp.json()["detail"] == "totp_required"

    armed = await client.post(
        "/api/v1/execution/mode",
        json={
            "mode": "live",
            "confirm": "LIVE",
            "totp_code": pyotp.TOTP(secret).now(),
        },
    )
    assert armed.status_code == 200
    assert armed.json()["mode"] == "live"
    assert armed.json()["live_connected"] is True

    disarmed = await client.post(
        "/api/v1/execution/mode",
        json={"mode": "paper", "confirm": "PAPER"},
    )
    assert disarmed.status_code == 200
    assert disarmed.json()["mode"] == "paper"
