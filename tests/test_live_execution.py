from collections.abc import AsyncIterator
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from structurebreak_api import execution_service
from structurebreak_api.models import (
    Base,
    ExchangeAccount,
    ExecutionSettings,
    PaperAccount,
    PaperApproval,
    Position,
    Tenant,
)


class FakeLiveClient:
    instances: list["FakeLiveClient"] = []

    def __init__(self, *args, **kwargs) -> None:
        self.orders: list[dict] = []
        self.traded = False
        self.closed = False
        FakeLiveClient.instances.append(self)

    async def exchange_info(self) -> dict:
        return {
            "symbols": [
                {
                    "symbol": "BTCUSDT",
                    "filters": [
                        {"filterType": "PRICE_FILTER", "tickSize": "0.1"},
                        {"filterType": "LOT_SIZE", "stepSize": "0.001"},
                    ],
                }
            ]
        }

    async def account(self) -> dict:
        return {"totalWalletBalance": "1000", "availableBalance": "1000"}

    async def position_risk(self, symbol: str | None = None) -> list[dict]:
        qty = "0.002" if self.traded else "0"
        row = {
            "symbol": "BTCUSDT",
            "positionAmt": qty,
            "entryPrice": "43000",
            "markPrice": "43000",
            "liquidationPrice": "39000",
            "leverage": "10",
            "positionSide": "BOTH",
            "unRealizedProfit": "0",
        }
        return [row]

    async def set_leverage(self, symbol: str, leverage: int) -> dict:
        return {}

    async def set_margin_mode(self, symbol: str, margin_mode: str) -> dict:
        return {}

    async def new_order(self, **params) -> dict:
        self.orders.append(params)
        if params.get("type") == "MARKET":
            self.traded = True
        return {
            "orderId": len(self.orders),
            "status": "NEW",
            "executedQty": params.get("quantity", "0"),
            "avgPrice": "43000",
        }

    async def cancel_all_orders(self, symbol: str) -> dict:
        return {}

    async def close(self) -> None:
        self.closed = True


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with factory() as db_session:
        yield db_session
    await engine.dispose()


async def test_live_approval_places_entry_with_protective_orders(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    FakeLiveClient.instances.clear()
    monkeypatch.setattr(execution_service, "BinanceFuturesClient", FakeLiveClient)
    monkeypatch.setattr(execution_service, "decrypt_secret", lambda token: "secret")

    async def fake_ticker(symbol: str) -> SimpleNamespace:
        return SimpleNamespace(last_price=43000.0)

    monkeypatch.setattr(execution_service, "fetch_ticker_route", fake_ticker)

    session.add(Tenant(id="tenant-1", name="Owner"))
    session.add(
        PaperAccount(
            id="paper-1",
            tenant_id="tenant-1",
            initial_equity=1000,
            peak_equity=1000,
            risk_pct=2,
            leverage=10,
            rr=2,
            timeframe="1h",
        )
    )
    session.add(
        ExchangeAccount(
            id="live-1",
            tenant_id="tenant-1",
            exchange="binance_usdm",
            label="live",
            testnet=False,
            api_key_encrypted="encrypted-key",
            api_secret_encrypted="encrypted-secret",
            permissions_ok=True,
            is_active=True,
        )
    )
    session.add(
        ExecutionSettings(
            tenant_id="tenant-1",
            mode="live",
            max_notional_usdt=100,
        )
    )
    approval = PaperApproval(
        id="approval-1",
        tenant_id="tenant-1",
        account_id="paper-1",
        symbol="BTCUSDT",
        timeframe="1h",
        side="long",
        status="pending",
        confidence=0.72,
        payload_json={
            "mode": "live",
            "exchange_account_id": "live-1",
            "entry": 43000,
            "stop": 42000,
            "take_profit": 45000,
            "qty": 0.002,
        },
        reasons_json=["test"],
    )
    session.add(approval)
    await session.commit()

    handled, ok, message = await execution_service.execute_live_approval(
        session, "tenant-1", "approval-1"
    )
    assert handled is True
    assert ok is True
    assert message == "approved"

    client = FakeLiveClient.instances[0]
    types = [order["type"] for order in client.orders]
    assert types == ["MARKET", "STOP_MARKET", "TAKE_PROFIT_MARKET"]
    entry, stop, take_profit = client.orders
    assert entry["side"] == "BUY"
    assert entry["quantity"] > 0
    assert stop["side"] == "SELL"
    assert stop["closePosition"] == "true"
    assert float(stop["stopPrice"]) == 42000
    assert take_profit["type"] == "TAKE_PROFIT_MARKET"
    assert float(take_profit["stopPrice"]) == 45000

    await session.refresh(approval)
    assert approval.status == "approved"

    position = await session.scalar(select(Position).where(Position.symbol == "BTCUSDT"))
    assert position is not None
    assert position.status == "open"
    assert position.side == "long"
