from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from structurebreak_core import Side, position_size

from .binance import BinanceFuturesClient


@dataclass
class OrderRequest:
    symbol: str
    side: Side
    entry: float
    stop: float
    take_profit: float | None
    equity: float
    risk_pct: float
    leverage: int
    step_size: float = 0.001
    reduce_only: bool = False
    client_order_id: str = field(default_factory=lambda: f"sb-{uuid.uuid4().hex[:20]}")
    order_type: str = "LIMIT"
    time_in_force: str = "GTC"


@dataclass
class OrderResult:
    client_order_id: str
    exchange_order_id: str | None
    status: str
    raw: dict[str, Any]


@dataclass
class PositionSnapshot:
    symbol: str
    side: str
    qty: float
    entry_price: float
    mark_price: float
    liquidation_price: float
    leverage: int
    unrealized_pnl: float


class OrderManager:
    """Thin OMS around the Binance client.

    This is the only place that should send orders. It enforces idempotent
    clientOrderIds and risk-based sizing before calling the exchange.
    """

    def __init__(self, client: BinanceFuturesClient) -> None:
        self.client = client

    def build_entry(self, request: OrderRequest) -> dict[str, Any]:
        side = "BUY" if request.side is Side.LONG else "SELL"
        sizing = position_size(
            equity=request.equity,
            risk_pct=request.risk_pct,
            entry=request.entry,
            stop=request.stop,
            step_size=request.step_size,
            leverage=request.leverage,
            side=request.side,
        )
        params: dict[str, Any] = {
            "symbol": request.symbol,
            "side": side,
            "type": request.order_type,
            "quantity": sizing.qty,
            "price": request.entry,
            "timeInForce": request.time_in_force,
            "newClientOrderId": request.client_order_id,
        }
        if request.order_type == "MARKET":
            params.pop("price", None)
            params.pop("timeInForce", None)
        if request.reduce_only:
            params["reduceOnly"] = "true"
        return params

    async def place_entry(self, request: OrderRequest) -> OrderResult:
        params = self.build_entry(request)
        raw = await self.client.new_order(**params)
        return OrderResult(
            client_order_id=request.client_order_id,
            exchange_order_id=str(raw.get("orderId")) if raw.get("orderId") else None,
            status=str(raw.get("status", "unknown")),
            raw=raw,
        )

    async def cancel(self, symbol: str, client_order_id: str) -> dict:
        return await self.client.cancel_order(symbol=symbol, client_order_id=client_order_id)

    async def cancel_all(self, symbol: str) -> dict:
        return await self.client.cancel_all_orders(symbol)

    async def snapshot(self, symbol: str) -> list[PositionSnapshot]:
        rows = await self.client.position_risk(symbol)
        snapshots: list[PositionSnapshot] = []
        for row in rows:
            qty = float(row.get("positionAmt", 0))
            if qty == 0:
                continue
            snapshots.append(
                PositionSnapshot(
                    symbol=row.get("symbol", symbol),
                    side="long" if qty > 0 else "short",
                    qty=abs(qty),
                    entry_price=float(row.get("entryPrice", 0)),
                    mark_price=float(row.get("markPrice", 0)),
                    liquidation_price=float(row.get("liquidationPrice", 0)),
                    leverage=int(float(row.get("leverage", 0))),
                    unrealized_pnl=float(row.get("unRealizedProfit", 0)),
                )
            )
        return snapshots

    async def reconcile(self, symbol: str) -> dict[str, Any]:
        positions = await self.snapshot(symbol)
        orders = await self.client.open_orders(symbol)
        return {
            "checked_at": datetime.now(UTC).isoformat(),
            "symbol": symbol,
            "positions": [position.__dict__ for position in positions],
            "open_orders": len(orders),
        }
