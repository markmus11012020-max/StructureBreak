from __future__ import annotations

import asyncio
import math
import uuid
from datetime import UTC, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from structurebreak_core import Side, liquidation_price, position_size
from structurebreak_execution import BinanceAPIError, BinanceFuturesClient

from .market_routes import ticker as fetch_ticker_route
from .models import (
    ExchangeAccount,
    ExecutionSettings,
    Order,
    PaperAccount,
    PaperApproval,
    Position,
    utcnow,
)
from .paper_service import (
    _dec,
    _evaluate,
    _event,
    _open_positions,
    build_plan,
    get_or_create_account,
)
from .secrets import decrypt_secret


async def get_execution_settings(session: AsyncSession, tenant_id: str) -> ExecutionSettings:
    settings = await session.get(ExecutionSettings, tenant_id)
    if settings is None:
        settings = ExecutionSettings(
            tenant_id=tenant_id,
            mode="paper",
            max_notional_usdt=100.0,
        )
        session.add(settings)
        await session.flush()
    return settings


async def get_live_account(
    session: AsyncSession, tenant_id: str
) -> ExchangeAccount | None:
    return await session.scalar(
        select(ExchangeAccount)
        .where(
            ExchangeAccount.tenant_id == tenant_id,
            ExchangeAccount.is_active.is_(True),
            ExchangeAccount.testnet.is_(False),
        )
        .order_by(ExchangeAccount.created_at)
        .limit(1)
    )


async def _live_open_positions(
    session: AsyncSession, account_id: str
) -> list[Position]:
    result = await session.execute(
        select(Position).where(
            Position.account_id == account_id,
            Position.status == "open",
        )
    )
    return list(result.scalars())


async def _pending_live_approvals(
    session: AsyncSession, paper_account_id: str
) -> list[PaperApproval]:
    result = await session.execute(
        select(PaperApproval).where(
            PaperApproval.account_id == paper_account_id,
            PaperApproval.status == "pending",
        )
    )
    return [
        item
        for item in result.scalars()
        if (item.payload_json or {}).get("mode") == "live"
    ]


async def execution_state(session: AsyncSession, tenant_id: str) -> dict[str, Any]:
    settings = await get_execution_settings(session, tenant_id)
    live = await get_live_account(session, tenant_id)
    paper = await get_or_create_account(session, tenant_id)
    pending = await _pending_live_approvals(session, paper.id)
    open_positions = await _live_open_positions(session, live.id) if live else []
    await session.commit()
    return {
        "mode": settings.mode,
        "armed_at": settings.armed_at,
        "live_connected": live is not None,
        "live_label": live.label if live else None,
        "live_testnet": live.testnet if live else None,
        "max_notional_usdt": _dec(settings.max_notional_usdt),
        "pending_live_approvals": len(pending),
        "open_live_positions": len(open_positions),
        "last_error": settings.last_error,
    }


async def set_execution_mode(
    session: AsyncSession,
    tenant_id: str,
    mode: str,
    *,
    confirm: str = "",
    max_notional_usdt: float | None = None,
) -> dict[str, Any]:
    settings = await get_execution_settings(session, tenant_id)
    live = await get_live_account(session, tenant_id)
    paper = await get_or_create_account(session, tenant_id)

    if mode == "live":
        if confirm != "LIVE":
            raise ValueError("type LIVE to enable real trading")
        if live is None or not live.permissions_ok:
            raise ValueError("connect a live Binance trade key first")
        if live.testnet:
            raise ValueError("live mode requires a non-testnet Binance account")
        paper_positions = await _open_positions(session, paper.id)
        if paper_positions:
            raise ValueError("close paper positions before switching to LIVE")
        if await _live_open_positions(session, live.id):
            raise ValueError("close live positions before re-arming LIVE")
        pending_result = await session.execute(
            select(PaperApproval).where(
                PaperApproval.account_id == paper.id,
                PaperApproval.status == "pending",
            )
        )
        for approval in pending_result.scalars():
            approval.status = "rejected"
            approval.resolved_at = utcnow()
            approval.payload_json = {
                **(approval.payload_json or {}),
                "reject_reason": "live mode enabled; stale approval",
            }
        settings.mode = "live"
        settings.armed_at = utcnow()
        if max_notional_usdt is not None:
            settings.max_notional_usdt = max_notional_usdt
        await _event(
            session,
            tenant_id=tenant_id,
            title="LIVE execution armed",
            summary=(
                f"Реальная торговля включена. Подтверждение каждой сделки. "
                f"max notional {_dec(settings.max_notional_usdt):.2f} USDT"
            ),
            category="risk",
            severity="critical",
        )
    elif mode == "paper":
        pending = await _pending_live_approvals(session, paper.id)
        for approval in pending:
            approval.status = "rejected"
            approval.resolved_at = utcnow()
            approval.payload_json = {
                **(approval.payload_json or {}),
                "reject_reason": "live mode disabled",
            }
        settings.mode = "paper"
        settings.armed_at = None
        await _event(
            session,
            tenant_id=tenant_id,
            title="LIVE execution disarmed",
            summary=(
                "Реальная торговля выключена, новые live-ордера не отправляются. "
                "Открытые live-позиции остаются под защитой биржевых SL/TP."
            ),
            category="risk",
            severity="warning",
        )
    else:
        raise ValueError("mode must be paper or live")

    settings.last_error = None
    await session.commit()
    return await execution_state(session, tenant_id)


async def _filters(
    client: BinanceFuturesClient, symbol: str
) -> tuple[float, float, float]:
    info = await client.exchange_info()
    tick = 0.01
    step = 0.001
    min_notional = 0.0
    for item in info.get("symbols", []):
        if item.get("symbol") != symbol:
            continue
        for current in item.get("filters", []):
            if current.get("filterType") == "PRICE_FILTER":
                tick = float(current.get("tickSize", tick))
            elif current.get("filterType") == "LOT_SIZE":
                step = float(current.get("stepSize", step))
            elif current.get("filterType") in {"MIN_NOTIONAL", "NOTIONAL"}:
                min_notional = float(current.get("notional", min_notional))
    return tick, step, min_notional


def _round_price(value: float, tick: float) -> float:
    if tick <= 0:
        return round(value, 8)
    return round(round(value / tick) * tick, 10)


def _floor_step(value: float, step: float) -> float:
    if step <= 0:
        return value
    return round(math.floor(value / step) * step, 10)


def _side_for_order(side: Side) -> str:
    return "BUY" if side is Side.LONG else "SELL"


def _exit_side(side: Side) -> str:
    return "SELL" if side is Side.LONG else "BUY"


async def _live_equity(client: BinanceFuturesClient) -> float:
    info = await client.account()
    for key in ("totalWalletBalance", "availableBalance", "totalMarginBalance"):
        value = float(info.get(key, 0) or 0)
        if value > 0:
            return value
    return 0.0


async def _position_for(
    client: BinanceFuturesClient, symbol: str
) -> dict[str, Any] | None:
    rows = await client.position_risk(symbol)
    for row in rows:
        if abs(float(row.get("positionAmt", 0) or 0)) > 0:
            return row
    return None


async def _emergency_close(
    client: BinanceFuturesClient,
    symbol: str,
    side: Side,
    entry_raw: dict[str, Any],
    position_side: str | None,
) -> None:
    try:
        await client.cancel_all_orders(symbol)
        row = await _position_for(client, symbol)
        qty = (
            abs(float(row.get("positionAmt", 0) or 0))
            if row is not None
            else float(entry_raw.get("executedQty", 0) or 0)
        )
        if qty > 0:
            await client.new_order(
                symbol=symbol,
                side=_exit_side(side),
                type="MARKET",
                quantity=qty,
                reduceOnly="true",
                positionSide=position_side,
            )
    except Exception:  # noqa: BLE001 - best-effort orphan protection
        pass


async def _position_side(
    client: BinanceFuturesClient, side: Side
) -> str | None:
    """Return LONG/SHORT for hedge mode, None for one-way mode."""
    rows = await client.position_risk()
    sides = {row.get("positionSide") for row in rows}
    if "BOTH" in sides or not (sides & {"LONG", "SHORT"}):
        return None
    return "LONG" if side is Side.LONG else "SHORT"


def _format_order(
    *,
    tenant_id: str,
    account_id: str,
    symbol: str,
    side: str,
    order_type: str,
    qty: float,
    price: float | None,
    stop_price: float | None,
    reduce_only: bool,
    client_order_id: str,
    raw: dict[str, Any],
    status: str = "new",
) -> Order:
    return Order(
        id=str(uuid.uuid4()),
        tenant_id=tenant_id,
        account_id=account_id,
        strategy_id=None,
        symbol=symbol,
        side=side,
        order_type=order_type,
        qty=qty,
        price=price,
        stop_price=stop_price,
        reduce_only=reduce_only,
        status=status,
        client_order_id=client_order_id,
        exchange_order_id=str(raw.get("orderId")) if raw.get("orderId") else None,
        filled_qty=float(raw.get("executedQty", 0) or 0),
        avg_price=float(raw.get("avgPrice", 0) or 0),
        raw_json=raw,
    )


async def live_cycle(session: AsyncSession, paper_account: PaperAccount) -> None:
    settings = await get_execution_settings(session, paper_account.tenant_id)
    if settings.mode != "live":
        return
    live = await get_live_account(session, paper_account.tenant_id)
    if live is None:
        settings.last_error = "live Binance account is not connected"
        return

    try:
        api_key = decrypt_secret(live.api_key_encrypted)
        api_secret = decrypt_secret(live.api_secret_encrypted)
    except ValueError as exc:
        settings.last_error = str(exc)
        return

    client = BinanceFuturesClient(api_key, api_secret, testnet=False, timeout=15.0)
    try:
        equity = await _live_equity(client)
        positions = await client.position_risk()
        info = await client.exchange_info()
        min_notional_by_symbol: dict[str, float] = {}
        for item in info.get("symbols", []):
            symbol_name = item.get("symbol")
            if symbol_name not in {"BTCUSDT", "PAXGUSDT"}:
                continue
            for current in item.get("filters", []):
                if current.get("filterType") in {"MIN_NOTIONAL", "NOTIONAL"}:
                    min_notional_by_symbol[symbol_name] = float(
                        current.get("notional", 0) or 0
                    )
    except BinanceAPIError as exc:
        settings.last_error = f"Binance: {exc.message}"
        return
    except Exception as exc:  # noqa: BLE001
        settings.last_error = f"Binance unavailable: {type(exc).__name__}"
        return
    finally:
        await client.close()

    open_live = [row for row in positions if abs(float(row.get("positionAmt", 0) or 0)) > 0]
    exchange_by_symbol = {
        str(row.get("symbol")): row
        for row in open_live
    }
    for tracked in await _live_open_positions(session, live.id):
        exchange_row = exchange_by_symbol.get(tracked.symbol)
        if exchange_row is None:
            tracked.status = "closed"
            tracked.closed_at = utcnow()
            tracked.unrealized_pnl = 0
            tracked.unrealized_pnl_pct = 0
            await _event(
                session,
                tenant_id=paper_account.tenant_id,
                title=f"LIVE {tracked.symbol} закрыт на бирже",
                summary="Позиция закрыта по SL/TP или вручную; DB синхронизирован.",
                category="trade",
                severity="warning",
                symbol=tracked.symbol,
            )
        else:
            mark = float(exchange_row.get("markPrice", 0) or 0)
            pnl = float(exchange_row.get("unRealizedProfit", 0) or 0)
            margin = (
                _dec(tracked.entry_price) * _dec(tracked.qty) / max(tracked.leverage, 1)
            )
            tracked.mark_price = mark
            tracked.unrealized_pnl = pnl
            tracked.unrealized_pnl_pct = pnl / margin * 100.0 if margin > 0 else 0.0

    if open_live:
        settings.last_error = None
        return
    if await _pending_live_approvals(session, paper_account.id):
        settings.last_error = None
        return
    if equity <= 0:
        settings.last_error = "live equity is zero"
        return

    for symbol in ("BTCUSDT", "PAXGUSDT"):
        try:
            evaluated = await _evaluate(symbol, paper_account.timeframe)
        except Exception as exc:  # noqa: BLE001
            settings.last_error = f"{symbol}: {type(exc).__name__}"
            continue
        if evaluated is None:
            continue
        candidate, candles, entry = evaluated
        if candidate.direction is None or candidate.decision.value == "no_trade":
            continue
        side = Side.LONG if candidate.direction == "long" else Side.SHORT
        plan, error = build_plan(
            candles,
            symbol=symbol,
            side=side,
            entry=entry,
            equity=equity,
            risk_pct=min(_dec(paper_account.risk_pct), 2.0),
            leverage=paper_account.leverage,
            rr=_dec(paper_account.rr),
            max_notional_cap=min(
                _dec(settings.max_notional_usdt),
                equity * paper_account.leverage * 0.5,
            ),
            confidence=candidate.confidence,
            timeframe=paper_account.timeframe,
            reasons=candidate.reasons,
            facts=candidate.facts,
        )
        if plan is None:
            settings.last_error = f"{symbol}: {error}"
            continue
        min_notional = min_notional_by_symbol.get(symbol, 0.0)
        if min_notional > 0 and plan.qty * entry < min_notional:
            settings.last_error = (
                f"{symbol}: notional {plan.qty * entry:.2f} below Binance "
                f"minimum {min_notional:.2f}"
            )
            continue

        approval = PaperApproval(
            id=str(uuid.uuid4()),
            tenant_id=paper_account.tenant_id,
            account_id=paper_account.id,
            symbol=symbol,
            timeframe=paper_account.timeframe,
            side=side.value,
            status="pending",
            confidence=candidate.confidence,
            payload_json={
                "mode": "live",
                "exchange_account_id": live.id,
                "entry": entry,
                "stop": plan.stop,
                "take_profit": plan.take_profit,
                "qty": plan.qty,
                "decision": candidate.decision.value,
                "facts": candidate.facts,
            },
            reasons_json=candidate.reasons,
            expires_at=utcnow() + timedelta(minutes=30),
        )
        session.add(approval)
        await _event(
            session,
            tenant_id=paper_account.tenant_id,
            title=f"LIVE: подтверждение {side.value} {symbol}",
            summary=(
                f"Реальный ордер будет отправлен только после approve. "
                f"Entry {entry:,.2f} · SL {plan.stop:,.2f} · TP {plan.take_profit:,.2f} · "
                f"qty {plan.qty} · {candidate.decision.value}"
            ),
            category="signal",
            severity="critical",
            symbol=symbol,
            payload={"mode": "live", "confidence": candidate.confidence, "entry": entry},
        )
        settings.last_error = None
        return


async def execute_live_approval(
    session: AsyncSession,
    tenant_id: str,
    approval_id: str,
) -> tuple[bool, bool, str]:
    """Returns (handled, ok, message). handled=False means it is a paper approval."""
    approval = await session.scalar(
        select(PaperApproval).where(
            PaperApproval.id == approval_id,
            PaperApproval.tenant_id == tenant_id,
        )
    )
    if approval is None:
        return False, False, "approval not found"
    payload = approval.payload_json or {}
    if payload.get("mode") != "live":
        return False, False, ""

    settings = await get_execution_settings(session, tenant_id)
    if settings.mode != "live":
        approval.status = "rejected"
        approval.resolved_at = utcnow()
        approval.payload_json = {**payload, "reject_reason": "live mode is off"}
        await session.commit()
        return True, False, "live mode is off"

    if approval.status != "pending":
        return True, False, f"approval is {approval.status}"
    expires = approval.expires_at
    if expires is not None:
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        if expires < utcnow():
            approval.status = "expired"
            approval.resolved_at = utcnow()
            await session.commit()
            return True, False, "approval expired"

    live = await get_live_account(session, tenant_id)
    if live is None:
        return True, False, "live Binance account is not connected"
    paper = await get_or_create_account(session, tenant_id)

    try:
        api_key = decrypt_secret(live.api_key_encrypted)
        api_secret = decrypt_secret(live.api_secret_encrypted)
    except ValueError as exc:
        return True, False, str(exc)

    symbol = approval.symbol
    side = Side.LONG if approval.side == "long" else Side.SHORT
    client = BinanceFuturesClient(api_key, api_secret, testnet=False, timeout=20.0)
    entered = False
    entry_raw: dict[str, Any] = {}
    position_side: str | None = None
    try:
        existing = await _position_for(client, symbol)
        if existing is not None:
            approval.status = "rejected"
            approval.resolved_at = utcnow()
            approval.payload_json = {**payload, "reject_reason": "position already open"}
            await session.commit()
            return True, False, "position already open"

        ticker = await fetch_ticker_route(symbol)
        entry = ticker.last_price
        original_entry = float(payload.get("entry") or entry)
        if original_entry > 0 and abs(entry - original_entry) / original_entry > 0.015:
            approval.status = "rejected"
            approval.resolved_at = utcnow()
            approval.payload_json = {
                **payload,
                "reject_reason": "price moved more than 1.5%",
            }
            await session.commit()
            return True, False, "price moved more than 1.5%; new approval required"

        stop = float(payload.get("stop") or 0)
        if stop <= 0:
            return True, False, "approval has no stop"
        if side is Side.LONG and stop >= entry:
            return True, False, "invalid stop for long"
        if side is Side.SHORT and stop <= entry:
            return True, False, "invalid stop for short"

        tick, step, min_notional = await _filters(client, symbol)
        equity = await _live_equity(client)
        if equity <= 0:
            return True, False, "live equity is zero"
        position_side = await _position_side(client, side)

        risk_pct = min(_dec(paper.risk_pct), 2.0)
        sizing = position_size(
            equity=equity,
            risk_pct=risk_pct,
            entry=entry,
            stop=stop,
            step_size=step,
            leverage=paper.leverage,
            side=side,
            max_notional=_dec(settings.max_notional_usdt),
        )
        qty = _floor_step(sizing.qty, step)
        margin_cap_notional = equity * paper.leverage * 0.5
        if qty * entry > margin_cap_notional:
            qty = _floor_step(margin_cap_notional / entry, step)
        if qty <= 0:
            return True, False, "live position size is zero"
        if min_notional > 0 and qty * entry < min_notional:
            approval.status = "rejected"
            approval.resolved_at = utcnow()
            approval.payload_json = {
                **payload,
                "reject_reason": (
                    f"notional {qty * entry:.2f} below exchange minimum "
                    f"{min_notional:.2f} USDT"
                ),
            }
            await _event(
                session,
                tenant_id=tenant_id,
                title=f"LIVE {symbol}: notional below Binance minimum",
                summary=(
                    f"qty {qty} × {entry:,.2f} = {qty * entry:,.2f} USDT, "
                    f"минимум {min_notional:,.2f} USDT. Увеличьте депозит или "
                    "используйте PAXGUSDT."
                ),
                category="risk",
                severity="critical",
                symbol=symbol,
            )
            await session.commit()
            return (
                True,
                False,
                f"notional below Binance minimum {min_notional:.2f} USDT",
            )
        if abs(entry - stop) * qty > equity * 0.05:
            return True, False, "live risk exceeds 5% of equity"

        await client.set_leverage(symbol, paper.leverage)
        try:
            await client.set_margin_mode(symbol, "ISOLATED")
        except BinanceAPIError as exc:
            if exc.code != -4046:
                # Cross margin is acceptable; the position is still protected by SL/TP.
                pass

        client_order_id = f"sb-live-{uuid.uuid4().hex[:16]}"
        entry_raw = await client.new_order(
            symbol=symbol,
            side=_side_for_order(side),
            type="MARKET",
            quantity=qty,
            positionSide=position_side,
            newClientOrderId=client_order_id,
        )
        entered = True
        row = None
        for _ in range(6):
            await asyncio.sleep(0.5)
            row = await _position_for(client, symbol)
            if row is not None:
                break
        if row is None:
            raise RuntimeError("position not found after market entry")
        actual_qty = abs(float(row.get("positionAmt", 0) or 0))
        actual_entry = float(row.get("entryPrice", 0) or entry)
        if actual_qty <= 0 or actual_entry <= 0:
            raise RuntimeError("invalid position after market entry")
        leverage = int(float(row.get("leverage", paper.leverage) or paper.leverage))
        liq = float(row.get("liquidationPrice", 0) or 0)
        if liq <= 0:
            liq = liquidation_price(actual_entry, leverage, side=side)

        tp = actual_entry + (
            (abs(actual_entry - stop) * _dec(paper.rr))
            if side is Side.LONG
            else -(abs(actual_entry - stop) * _dec(paper.rr))
        )
        stop_rounded = _round_price(stop, tick)
        tp_rounded = _round_price(tp, tick)
        exit_side = _exit_side(side)
        sl_id = f"sb-sl-{uuid.uuid4().hex[:16]}"
        tp_id = f"sb-tp-{uuid.uuid4().hex[:16]}"
        sl_raw = await client.new_order(
            symbol=symbol,
            side=exit_side,
            type="STOP_MARKET",
            stopPrice=stop_rounded,
            closePosition="true",
            workingType="MARK_PRICE",
            positionSide=position_side,
            newClientOrderId=sl_id,
        )
        tp_raw = await client.new_order(
            symbol=symbol,
            side=exit_side,
            type="TAKE_PROFIT_MARKET",
            stopPrice=tp_rounded,
            closePosition="true",
            workingType="MARK_PRICE",
            positionSide=position_side,
            newClientOrderId=tp_id,
        )

        now = utcnow()
        position = Position(
            id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            account_id=live.id,
            strategy_id=None,
            symbol=symbol,
            side=side.value,
            qty=actual_qty,
            entry_price=actual_entry,
            mark_price=actual_entry,
            liquidation_price=liq,
            leverage=leverage,
            margin_mode="isolated",
            unrealized_pnl=0,
            unrealized_pnl_pct=0,
            funding=0,
            status="open",
            opened_at=now,
        )
        session.add(position)
        session.add(
            _format_order(
                tenant_id=tenant_id,
                account_id=live.id,
                symbol=symbol,
                side=_side_for_order(side),
                order_type="MARKET",
                qty=actual_qty,
                price=None,
                stop_price=None,
                reduce_only=False,
                client_order_id=client_order_id,
                raw=entry_raw,
                status="filled",
            )
        )
        session.add(
            _format_order(
                tenant_id=tenant_id,
                account_id=live.id,
                symbol=symbol,
                side=exit_side,
                order_type="STOP_MARKET",
                qty=0,
                price=None,
                stop_price=stop_rounded,
                reduce_only=True,
                client_order_id=sl_id,
                raw=sl_raw,
            )
        )
        session.add(
            _format_order(
                tenant_id=tenant_id,
                account_id=live.id,
                symbol=symbol,
                side=exit_side,
                order_type="TAKE_PROFIT_MARKET",
                qty=0,
                price=None,
                stop_price=tp_rounded,
                reduce_only=True,
                client_order_id=tp_id,
                raw=tp_raw,
            )
        )

        approval.status = "approved"
        approval.resolved_at = now
        approval.payload_json = {
            **payload,
            "executed_entry": actual_entry,
            "executed_stop": stop_rounded,
            "executed_tp": tp_rounded,
            "executed_qty": actual_qty,
            "exchange_position_id": position.id,
        }
        await _event(
            session,
            tenant_id=tenant_id,
            title=f"LIVE {side.value.upper()} {symbol} открыт",
            summary=(
                f"Реальный ордер исполнен. Entry {actual_entry:,.2f} · "
                f"SL {stop_rounded:,.2f} · TP {tp_rounded:,.2f} · qty {actual_qty}"
            ),
            category="trade",
            severity="critical",
            symbol=symbol,
            payload={"mode": "live", "entry": actual_entry, "qty": actual_qty},
        )
        await session.commit()
        return True, True, "approved"
    except BinanceAPIError as exc:
        if entered:
            await _emergency_close(client, symbol, side, entry_raw, position_side)
        approval.status = "rejected"
        approval.resolved_at = utcnow()
        approval.payload_json = {**payload, "reject_reason": exc.message}
        await _event(
            session,
            tenant_id=tenant_id,
            title=f"LIVE {symbol}: execution rejected",
            summary=exc.message,
            category="risk",
            severity="critical",
            symbol=symbol,
        )
        await session.commit()
        return True, False, f"Binance rejected: {exc.message}"
    except Exception as exc:  # noqa: BLE001
        if entered:
            await _emergency_close(client, symbol, side, entry_raw, position_side)
        approval.status = "rejected"
        approval.resolved_at = utcnow()
        approval.payload_json = {
            **payload,
            "reject_reason": f"{type(exc).__name__}: {exc}",
        }
        await _event(
            session,
            tenant_id=tenant_id,
            title=f"LIVE {symbol}: execution failed",
            summary=f"{type(exc).__name__}: {exc}",
            category="risk",
            severity="critical",
            symbol=symbol,
        )
        await session.commit()
        return True, False, f"live execution failed: {type(exc).__name__}"
    finally:
        await client.close()


async def close_live_position(
    session: AsyncSession, tenant_id: str, symbol: str
) -> tuple[bool, str]:
    live = await get_live_account(session, tenant_id)
    if live is None:
        return False, "live Binance account is not connected"
    try:
        api_key = decrypt_secret(live.api_key_encrypted)
        api_secret = decrypt_secret(live.api_secret_encrypted)
    except ValueError as exc:
        return False, str(exc)
    client = BinanceFuturesClient(api_key, api_secret, testnet=False, timeout=20.0)
    try:
        row = await _position_for(client, symbol.upper())
        if row is None:
            return False, "no open exchange position"
        qty = abs(float(row.get("positionAmt", 0) or 0))
        side = Side.LONG if float(row.get("positionAmt", 0)) > 0 else Side.SHORT
        position_side = row.get("positionSide")
        if position_side == "BOTH":
            position_side = None
        await client.cancel_all_orders(symbol.upper())
        await client.new_order(
            symbol=symbol.upper(),
            side=_exit_side(side),
            type="MARKET",
            quantity=qty,
            reduceOnly="true",
            positionSide=position_side,
        )
        result = await session.execute(
            select(Position).where(
                Position.account_id == live.id,
                Position.symbol == symbol.upper(),
                Position.status == "open",
            )
        )
        for position in result.scalars():
            position.status = "closed"
            position.closed_at = utcnow()
        await _event(
            session,
            tenant_id=tenant_id,
            title=f"LIVE {symbol.upper()} закрыт вручную",
            summary=f"Market close qty {qty}",
            category="trade",
            severity="warning",
            symbol=symbol.upper(),
        )
        await session.commit()
        return True, "closed"
    except BinanceAPIError as exc:
        return False, f"Binance rejected: {exc.message}"
    except Exception as exc:  # noqa: BLE001
        return False, f"close failed: {type(exc).__name__}"
    finally:
        await client.close()


async def flatten_live_positions(
    session: AsyncSession, tenant_id: str
) -> tuple[int, str]:
    live = await get_live_account(session, tenant_id)
    if live is None:
        return 0, "live account is not connected"
    symbols: set[str] = set()
    try:
        api_key = decrypt_secret(live.api_key_encrypted)
        api_secret = decrypt_secret(live.api_secret_encrypted)
        client = BinanceFuturesClient(api_key, api_secret, testnet=False, timeout=20.0)
        try:
            rows = await client.position_risk()
        finally:
            await client.close()
        symbols = {
            str(row.get("symbol"))
            for row in rows
            if abs(float(row.get("positionAmt", 0) or 0)) > 0
        }
    except Exception:  # noqa: BLE001 - fall back to tracked DB positions
        symbols = set()
    if not symbols:
        symbols = {
            position.symbol for position in await _live_open_positions(session, live.id)
        }

    closed = 0
    errors: list[str] = []
    for symbol in sorted(symbols):
        ok, message = await close_live_position(session, tenant_id, symbol)
        if ok:
            closed += 1
        else:
            errors.append(f"{symbol}: {message}")
    return closed, "; ".join(errors)
