from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from structurebreak_core import (
    Candle,
    Decision,
    Side,
    StrategyConfig,
    TimeframeState,
    analyze_structure,
    atr,
    liquidation_price,
    position_size,
)
from structurebreak_engine import StrategyEngine

from .market_routes import fetch_klines
from .market_routes import ticker as fetch_ticker_route
from .models import (
    Event,
    ExecutionSettings,
    NotificationOutbox,
    PaperAccount,
    PaperApproval,
    PaperPosition,
    PaperTrade,
    utcnow,
)

SYMBOLS = ("BTCUSDT", "PAXGUSDT")
FEE_RATE = 0.0004  # taker fee per side, conservative USDM estimate
APPROVAL_TTL = timedelta(minutes=30)
MAX_POSITIONS = 3
MAX_PORTFOLIO_HEAT_PCT = 10.0
MAX_DAILY_LOSS_PCT = 10.0
MAX_DRAWDOWN_PCT = 20.0


@dataclass
class TradePlan:
    symbol: str
    side: Side
    entry: float
    stop: float
    take_profit: float
    qty: float
    notional: float
    margin: float
    risk_amount: float
    liquidation_price: float
    leverage: int
    confidence: float
    timeframe: str
    reasons: list[str]
    facts: dict[str, Any]


def _dec(value: Any) -> float:
    return float(value or 0)


def _step_for(symbol: str) -> float:
    return 0.001 if symbol.upper() == "BTCUSDT" else 0.01


async def get_or_create_account(session: AsyncSession, tenant_id: str) -> PaperAccount:
    result = await session.execute(select(PaperAccount).where(PaperAccount.tenant_id == tenant_id))
    account = result.scalar_one_or_none()
    if account is None:
        account = PaperAccount(
            id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            initial_equity=10_000.0,
            peak_equity=10_000.0,
        )
        session.add(account)
        await session.flush()
    return account


async def _open_positions(session: AsyncSession, account_id: str) -> list[PaperPosition]:
    result = await session.execute(
        select(PaperPosition)
        .where(PaperPosition.account_id == account_id, PaperPosition.status == "open")
        .order_by(PaperPosition.opened_at)
    )
    return list(result.scalars())


async def _closed_trades(session: AsyncSession, account_id: str, limit: int = 100) -> list[PaperTrade]:
    result = await session.execute(
        select(PaperTrade)
        .where(PaperTrade.account_id == account_id)
        .order_by(PaperTrade.closed_at.desc())
        .limit(limit)
    )
    return list(result.scalars())


async def _realized_pnl(session: AsyncSession, account_id: str) -> float:
    result = await session.execute(
        select(func.coalesce(func.sum(PaperTrade.pnl), 0)).where(PaperTrade.account_id == account_id)
    )
    return _dec(result.scalar_one())


async def _daily_realized_pnl(session: AsyncSession, account_id: str) -> float:
    start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    result = await session.execute(
        select(func.coalesce(func.sum(PaperTrade.pnl), 0)).where(
            PaperTrade.account_id == account_id,
            PaperTrade.closed_at >= start,
        )
    )
    return _dec(result.scalar_one())


async def _metrics(
    session: AsyncSession,
    account: PaperAccount,
    positions: list[PaperPosition] | None = None,
) -> dict[str, float]:
    if positions is None:
        positions = await _open_positions(session, account.id)
    realized = await _realized_pnl(session, account.id)
    daily_realized = await _daily_realized_pnl(session, account.id)
    open_pnl = sum(_dec(item.unrealized_pnl) for item in positions)
    equity = _dec(account.initial_equity) + realized + open_pnl
    heat = 0.0
    if equity > 0:
        heat = (
            sum(abs(_dec(item.entry_price) - _dec(item.stop_price)) * _dec(item.qty) for item in positions)
            / equity
            * 100.0
        )
    peak = max(_dec(account.peak_equity), equity)
    drawdown = (peak - equity) / peak * 100.0 if peak > 0 else 0.0
    day_base = max(_dec(account.initial_equity) + realized - daily_realized, 1e-9)
    daily_pct = (daily_realized + open_pnl) / day_base * 100.0
    return {
        "equity": equity,
        "open_pnl": open_pnl,
        "realized_pnl": realized,
        "daily_pnl_pct": daily_pct,
        "portfolio_heat_pct": heat,
        "drawdown_pct": drawdown,
        "peak_equity": peak,
    }


def _serialize_position(position: PaperPosition) -> dict[str, Any]:
    mark = _dec(position.mark_price)
    liq = _dec(position.liquidation_price)
    distance = abs(mark - liq) / mark * 100.0 if mark > 0 else 0.0
    return {
        "id": position.id,
        "symbol": position.symbol,
        "side": position.side,
        "qty": _dec(position.qty),
        "entry_price": _dec(position.entry_price),
        "stop_price": _dec(position.stop_price),
        "take_profit": _dec(position.take_profit),
        "mark_price": mark,
        "liquidation_price": liq,
        "leverage": position.leverage,
        "margin": _dec(position.margin),
        "unrealized_pnl": _dec(position.unrealized_pnl),
        "unrealized_pnl_pct": _dec(position.unrealized_pnl_pct),
        "distance_to_liq_pct": distance,
        "opened_at": position.opened_at,
    }


def _serialize_trade(trade: PaperTrade) -> dict[str, Any]:
    return {
        "id": trade.id,
        "symbol": trade.symbol,
        "side": trade.side,
        "entry_price": _dec(trade.entry_price),
        "exit_price": _dec(trade.exit_price),
        "qty": _dec(trade.qty),
        "pnl": _dec(trade.pnl),
        "pnl_pct": _dec(trade.pnl_pct),
        "r_multiple": _dec(trade.r_multiple),
        "fees": _dec(trade.fees),
        "reason": trade.reason,
        "opened_at": trade.opened_at,
        "closed_at": trade.closed_at,
    }


def _serialize_approval(approval: PaperApproval) -> dict[str, Any]:
    return {
        "id": approval.id,
        "symbol": approval.symbol,
        "timeframe": approval.timeframe,
        "side": approval.side,
        "status": approval.status,
        "confidence": _dec(approval.confidence),
        "reasons": approval.reasons_json or [],
        "payload": approval.payload_json or {},
        "created_at": approval.created_at,
        "expires_at": approval.expires_at,
    }


async def _stats(session: AsyncSession, account_id: str) -> dict[str, Any]:
    result = await session.execute(select(PaperTrade).where(PaperTrade.account_id == account_id))
    trades = list(result.scalars())
    if not trades:
        return {"trades_count": 0, "win_rate": 0.0, "profit_factor": 0.0, "avg_r": 0.0, "total_pnl": 0.0}
    wins = [item for item in trades if _dec(item.pnl) > 0]
    gross_profit = sum(_dec(item.pnl) for item in wins)
    gross_loss = abs(sum(_dec(item.pnl) for item in trades if _dec(item.pnl) < 0))
    return {
        "trades_count": len(trades),
        "win_rate": len(wins) / len(trades) * 100.0,
        "profit_factor": gross_profit / gross_loss if gross_loss > 0 else float(gross_profit > 0) * 99.0,
        "avg_r": sum(_dec(item.r_multiple) for item in trades) / len(trades),
        "total_pnl": sum(_dec(item.pnl) for item in trades),
    }


async def _expire_approvals(session: AsyncSession, account_id: str) -> None:
    now = utcnow()
    result = await session.execute(
        select(PaperApproval).where(
            PaperApproval.account_id == account_id,
            PaperApproval.status == "pending",
            PaperApproval.expires_at.is_not(None),
            PaperApproval.expires_at < now,
        )
    )
    for approval in result.scalars():
        approval.status = "expired"
        approval.resolved_at = now


async def paper_state(session: AsyncSession, tenant_id: str) -> dict[str, Any]:
    account = await get_or_create_account(session, tenant_id)
    await _expire_approvals(session, account.id)
    positions = await _open_positions(session, account.id)
    approvals_result = await session.execute(
        select(PaperApproval)
        .where(PaperApproval.account_id == account.id, PaperApproval.status == "pending")
        .order_by(PaperApproval.created_at.desc())
    )
    approvals = list(approvals_result.scalars())
    trades = await _closed_trades(session, account.id, limit=30)
    metrics = await _metrics(session, account, positions)
    if metrics["peak_equity"] > _dec(account.peak_equity):
        account.peak_equity = metrics["peak_equity"]
    stats = await _stats(session, account.id)
    await session.commit()
    return {
        "account": {
            "id": account.id,
            "initial_equity": _dec(account.initial_equity),
            "equity": metrics["equity"],
            "peak_equity": metrics["peak_equity"],
            "open_pnl": metrics["open_pnl"],
            "realized_pnl": metrics["realized_pnl"],
            "daily_pnl_pct": metrics["daily_pnl_pct"],
            "drawdown_pct": metrics["drawdown_pct"],
            "risk_pct": _dec(account.risk_pct),
            "leverage": account.leverage,
            "rr": _dec(account.rr),
            "timeframe": account.timeframe,
            "is_running": account.is_running,
            "halted": account.halted,
            "halt_reason": account.halt_reason or "",
            "portfolio_heat_pct": metrics["portfolio_heat_pct"],
            "max_positions": MAX_POSITIONS,
            "max_portfolio_heat_pct": MAX_PORTFOLIO_HEAT_PCT,
            "max_daily_loss_pct": MAX_DAILY_LOSS_PCT,
            "max_drawdown_pct": MAX_DRAWDOWN_PCT,
            "last_cycle_at": account.last_cycle_at,
            "last_error": account.last_error,
        },
        "positions": [_serialize_position(item) for item in positions],
        "approvals": [_serialize_approval(item) for item in approvals],
        "trades": [_serialize_trade(item) for item in trades],
        "stats": stats,
    }


async def set_running(session: AsyncSession, tenant_id: str, running: bool) -> dict[str, Any]:
    account = await get_or_create_account(session, tenant_id)
    account.is_running = running
    if running:
        account.halted = False
        account.halt_reason = ""
        account.last_error = None
    await session.commit()
    return await paper_state(session, tenant_id)


async def update_settings(
    session: AsyncSession,
    tenant_id: str,
    *,
    risk_pct: float | None = None,
    leverage: int | None = None,
    rr: float | None = None,
    timeframe: str | None = None,
) -> dict[str, Any]:
    account = await get_or_create_account(session, tenant_id)
    if risk_pct is not None:
        account.risk_pct = risk_pct
    if leverage is not None:
        account.leverage = leverage
    if rr is not None:
        account.rr = rr
    if timeframe is not None:
        if timeframe not in {"15m", "1h", "4h"}:
            raise ValueError("timeframe must be 15m, 1h or 4h")
        account.timeframe = timeframe
    await session.commit()
    return await paper_state(session, tenant_id)


def build_plan(
    candles: list[Candle],
    *,
    symbol: str,
    side: Side,
    entry: float,
    equity: float,
    risk_pct: float,
    leverage: int,
    rr: float,
    max_notional_cap: float | None = None,
    confidence: float,
    timeframe: str,
    reasons: list[str],
    facts: dict[str, Any],
) -> tuple[TradePlan | None, str]:
    if len(candles) < 40:
        return None, "not enough candles"
    atr_values = atr(candles, 14)
    atr_value = atr_values[-1] if atr_values else max(candles[-1].high - candles[-1].low, 1e-9)
    window = candles[-12:]
    if side is Side.LONG:
        stop = min(item.low for item in window) - atr_value * 0.5
        if stop >= entry * 0.997:
            stop = entry - max(entry * 0.005, atr_value)
    else:
        stop = max(item.high for item in window) + atr_value * 0.5
        if stop <= entry * 1.003:
            stop = entry + max(entry * 0.005, atr_value)

    stop_distance = abs(entry - stop)
    stop_pct = stop_distance / entry * 100.0
    if stop_pct > 8.0:
        return None, f"stop distance {stop_pct:.1f}% exceeds 8%"
    if stop_pct < 0.15:
        return None, f"stop distance {stop_pct:.2f}% too tight"

    max_notional = equity * leverage / MAX_POSITIONS
    if max_notional_cap is not None:
        max_notional = min(max_notional, max_notional_cap)
    sizing = position_size(
        equity=equity,
        risk_pct=risk_pct,
        entry=entry,
        stop=stop,
        step_size=_step_for(symbol),
        leverage=leverage,
        side=side,
        max_notional=max_notional,
    )
    if sizing.qty <= 0:
        return None, "position size is zero"
    if sizing.margin > equity * 0.4:
        return None, "margin per trade exceeds 40% of equity"
    actual_risk = stop_distance * sizing.qty
    if actual_risk > equity * 0.05:
        return None, "minimum lot risk exceeds 5% of equity"

    liq = liquidation_price(entry, leverage, side=side)
    if side is Side.LONG and stop <= liq:
        return None, "stop is beyond liquidation price"
    if side is Side.SHORT and stop >= liq:
        return None, "stop is beyond liquidation price"

    sign = 1.0 if side is Side.LONG else -1.0
    take_profit = entry + sign * stop_distance * rr
    return (
        TradePlan(
            symbol=symbol,
            side=side,
            entry=entry,
            stop=stop,
            take_profit=take_profit,
            qty=sizing.qty,
            notional=sizing.notional,
            margin=sizing.margin,
            risk_amount=actual_risk,
            liquidation_price=liq,
            leverage=leverage,
            confidence=confidence,
            timeframe=timeframe,
            reasons=reasons,
            facts=facts,
        ),
        "",
    )


async def _event(
    session: AsyncSession,
    *,
    tenant_id: str,
    title: str,
    summary: str,
    category: str,
    severity: str = "info",
    symbol: str | None = None,
    payload: dict[str, Any] | None = None,
) -> None:
    session.add(
        Event(
            id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            severity=severity,
            category=category,
            symbol=symbol,
            title=title,
            summary=summary,
            payload=payload or {},
        )
    )
    session.add(
        NotificationOutbox(
            id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            event=category,
            title=title,
            body=summary,
            severity=severity,
            symbol=symbol,
            status="pending",
        )
    )


async def _open_position(
    session: AsyncSession,
    account: PaperAccount,
    plan: TradePlan,
    signal: dict[str, Any],
) -> PaperPosition:
    position = PaperPosition(
        id=str(uuid.uuid4()),
        tenant_id=account.tenant_id,
        account_id=account.id,
        symbol=plan.symbol,
        side=plan.side.value,
        qty=plan.qty,
        entry_price=plan.entry,
        stop_price=plan.stop,
        take_profit=plan.take_profit,
        mark_price=plan.entry,
        liquidation_price=plan.liquidation_price,
        leverage=plan.leverage,
        margin=plan.margin,
        unrealized_pnl=0.0,
        unrealized_pnl_pct=0.0,
        status="open",
        signal_json=signal,
        opened_at=utcnow(),
    )
    session.add(position)
    await _event(
        session,
        tenant_id=account.tenant_id,
        title=f"Paper {plan.side.value.upper()} {plan.symbol} открыт",
        summary=(
            f"Вход {plan.entry:,.2f} · SL {plan.stop:,.2f} · TP {plan.take_profit:,.2f} · "
            f"qty {plan.qty} · риск {plan.risk_amount:,.2f} USDT"
        ),
        category="trade",
        symbol=plan.symbol,
        payload={
            "entry": plan.entry,
            "stop": plan.stop,
            "take_profit": plan.take_profit,
            "qty": plan.qty,
            "confidence": plan.confidence,
        },
    )
    await session.flush()
    return position


async def _close_position(
    session: AsyncSession,
    account: PaperAccount,
    position: PaperPosition,
    exit_price: float,
    reason: str,
) -> PaperTrade:
    entry = _dec(position.entry_price)
    qty = _dec(position.qty)
    side = Side(position.side)
    gross = (exit_price - entry) * qty if side is Side.LONG else (entry - exit_price) * qty
    fees = (entry + exit_price) * qty * FEE_RATE
    net = gross - fees
    margin = max(_dec(position.margin), 1e-9)
    risk_amount = max(abs(entry - _dec(position.stop_price)) * qty, 1e-9)
    now = utcnow()
    trade = PaperTrade(
        id=str(uuid.uuid4()),
        tenant_id=account.tenant_id,
        account_id=account.id,
        position_id=position.id,
        symbol=position.symbol,
        side=position.side,
        entry_price=entry,
        exit_price=exit_price,
        qty=qty,
        pnl=net,
        pnl_pct=net / margin * 100.0,
        fees=fees,
        r_multiple=net / risk_amount,
        reason=reason,
        signal_json=position.signal_json or {},
        opened_at=position.opened_at,
        closed_at=now,
    )
    session.add(trade)
    position.status = "closed"
    position.mark_price = exit_price
    position.unrealized_pnl = net
    position.unrealized_pnl_pct = net / margin * 100.0
    position.reason = reason
    position.closed_at = now
    await _event(
        session,
        tenant_id=account.tenant_id,
        title=f"Paper {position.side.upper()} {position.symbol} закрыт · {reason}",
        summary=f"Выход {exit_price:,.2f} · PnL {net:,.2f} USDT · R {net / risk_amount:.2f}",
        category="trade",
        severity="info" if net >= 0 else "warning",
        symbol=position.symbol,
        payload={"exit": exit_price, "pnl": net, "reason": reason},
    )
    await session.flush()
    return trade


async def _mark_and_exit(
    session: AsyncSession,
    account: PaperAccount,
    price_by_symbol: dict[str, float],
) -> None:
    for position in await _open_positions(session, account.id):
        mark = price_by_symbol.get(position.symbol)
        if mark is None:
            continue
        side = Side(position.side)
        entry = _dec(position.entry_price)
        qty = _dec(position.qty)
        stop = _dec(position.stop_price)
        tp = _dec(position.take_profit)
        liq = _dec(position.liquidation_price)
        hit_liq = (side is Side.LONG and mark <= liq) or (side is Side.SHORT and mark >= liq)
        hit_stop = (side is Side.LONG and mark <= stop) or (side is Side.SHORT and mark >= stop)
        hit_tp = (side is Side.LONG and mark >= tp) or (side is Side.SHORT and mark <= tp)
        if hit_liq:
            await _close_position(session, account, position, liq, "liquidation")
            continue
        if hit_stop:
            await _close_position(session, account, position, stop, "stop_loss")
            continue
        if hit_tp:
            await _close_position(session, account, position, tp, "take_profit")
            continue
        pnl = (mark - entry) * qty if side is Side.LONG else (entry - mark) * qty
        margin = max(_dec(position.margin), 1e-9)
        position.mark_price = mark
        position.unrealized_pnl = pnl
        position.unrealized_pnl_pct = pnl / margin * 100.0


async def _htf_state(
    symbol: str, config: StrategyConfig, timeframe: str = "4h"
) -> TimeframeState | None:
    try:
        candles = await fetch_klines(symbol, timeframe, 200)
    except Exception:  # noqa: BLE001 - market data failure must not crash the cycle
        return None
    if len(candles) < 30:
        return None
    structure = analyze_structure(candles, config)
    last_event = structure.last_choch or structure.last_bos
    return TimeframeState(
        timeframe=timeframe,
        trend=structure.trend,
        last_event=last_event.type if last_event else None,
        confidence=0.7 if last_event else 0.3,
    )


async def _evaluate(symbol: str, timeframe: str) -> tuple[Any, list[Candle], float] | None:
    config = StrategyConfig()
    candles = await fetch_klines(symbol, timeframe, 500)
    if len(candles) < 60:
        return None
    ticker = await fetch_ticker_route(symbol)
    htf_timeframe = "1d" if timeframe == "4h" else "4h"
    htf = await _htf_state(symbol, config, htf_timeframe)
    if htf is None:
        return None
    structure = analyze_structure(candles, config)
    last_event = structure.last_choch or structure.last_bos
    ltf = TimeframeState(
        timeframe=timeframe,
        trend=structure.trend,
        last_event=last_event.type if last_event else None,
        confidence=0.7 if last_event else 0.3,
    )
    candidate = StrategyEngine(config).evaluate(
        candles,
        symbol,
        timeframe,
        htf_state=htf,
        ltf_state=ltf,
    )
    return candidate, candles, ticker.last_price


async def _pending_approval(
    session: AsyncSession, account_id: str, symbol: str
) -> PaperApproval | None:
    result = await session.execute(
        select(PaperApproval).where(
            PaperApproval.account_id == account_id,
            PaperApproval.symbol == symbol,
            PaperApproval.status == "pending",
        )
    )
    return result.scalar_one_or_none()


async def _create_approval(
    session: AsyncSession,
    account: PaperAccount,
    candidate: Any,
    entry: float,
    plan: TradePlan,
) -> PaperApproval:
    approval = PaperApproval(
        id=str(uuid.uuid4()),
        tenant_id=account.tenant_id,
        account_id=account.id,
        symbol=candidate.symbol,
        timeframe=candidate.timeframe,
        side=candidate.direction or "long",
        status="pending",
        confidence=candidate.confidence,
        payload_json={
            "entry": entry,
            "stop": plan.stop,
            "take_profit": plan.take_profit,
            "qty": plan.qty,
            "decision": candidate.decision.value,
            "facts": candidate.facts,
        },
        reasons_json=candidate.reasons,
        expires_at=utcnow() + APPROVAL_TTL,
    )
    session.add(approval)
    await _event(
        session,
        tenant_id=account.tenant_id,
        title=f"HITL: подтверждение {candidate.direction} {candidate.symbol}",
        summary="; ".join(candidate.reasons) or "confidence below auto threshold",
        category="signal",
        severity="warning",
        symbol=candidate.symbol,
        payload={"confidence": candidate.confidence, "entry": entry},
    )
    await session.flush()
    return approval


async def _execute_approval(
    session: AsyncSession,
    account: PaperAccount,
    approval: PaperApproval,
    *,
    approve: bool,
) -> tuple[bool, str]:
    if approval.status != "pending":
        return False, f"approval is {approval.status}"
    if not approve:
        approval.status = "rejected"
        approval.resolved_at = utcnow()
        return True, "rejected"
    positions = await _open_positions(session, account.id)
    if any(item.symbol == approval.symbol for item in positions):
        approval.status = "rejected"
        approval.resolved_at = utcnow()
        return False, "position already open"
    try:
        evaluated = await _evaluate(approval.symbol, approval.timeframe)
    except Exception as exc:  # noqa: BLE001
        return False, f"market data error: {exc}"
    if evaluated is None:
        return False, "not enough market data"
    candidate, candles, entry = evaluated
    if candidate.direction is None:
        return False, "no direction on re-evaluation"
    if candidate.direction != approval.side:
        approval.status = "rejected"
        approval.resolved_at = utcnow()
        approval.payload_json = {
            **(approval.payload_json or {}),
            "reject_reason": "setup direction changed",
        }
        return False, "setup direction changed; new approval required"
    side = Side.LONG if candidate.direction == "long" else Side.SHORT
    metrics = await _metrics(session, account)
    plan, error = build_plan(
        candles,
        symbol=approval.symbol,
        side=side,
        entry=entry,
        equity=metrics["equity"],
        risk_pct=_dec(account.risk_pct),
        leverage=account.leverage,
        rr=_dec(account.rr),
        confidence=candidate.confidence,
        timeframe=approval.timeframe,
        reasons=candidate.reasons,
        facts=candidate.facts,
    )
    if plan is None:
        approval.status = "rejected"
        approval.resolved_at = utcnow()
        approval.payload_json = {**(approval.payload_json or {}), "reject_reason": error}
        return False, error
    await _open_position(
        session,
        account,
        plan,
        {"source": "hitl", "approval_id": approval.id, "facts": candidate.facts},
    )
    approval.status = "approved"
    approval.resolved_at = utcnow()
    approval.payload_json = {
        **(approval.payload_json or {}),
        "executed_entry": plan.entry,
        "executed_stop": plan.stop,
        "executed_tp": plan.take_profit,
        "executed_qty": plan.qty,
    }
    return True, "approved"


async def decide_approval(
    session: AsyncSession, tenant_id: str, approval_id: str, approve: bool
) -> tuple[bool, str]:
    account = await get_or_create_account(session, tenant_id)
    result = await session.execute(
        select(PaperApproval).where(
            PaperApproval.id == approval_id,
            PaperApproval.account_id == account.id,
        )
    )
    approval = result.scalar_one_or_none()
    if approval is None:
        return False, "approval not found"
    ok, message = await _execute_approval(session, account, approval, approve=approve)
    await session.commit()
    return ok, message


async def close_position_manual(
    session: AsyncSession, tenant_id: str, position_id: str
) -> tuple[bool, str]:
    account = await get_or_create_account(session, tenant_id)
    result = await session.execute(
        select(PaperPosition).where(
            PaperPosition.id == position_id,
            PaperPosition.account_id == account.id,
            PaperPosition.status == "open",
        )
    )
    position = result.scalar_one_or_none()
    if position is None:
        return False, "open position not found"
    try:
        ticker = await fetch_ticker_route(position.symbol)
    except Exception:  # noqa: BLE001
        ticker = None
    exit_price = ticker.last_price if ticker else _dec(position.mark_price) or _dec(position.entry_price)
    await _close_position(session, account, position, exit_price, "manual")
    await session.commit()
    return True, "closed"


async def run_cycle(session: AsyncSession, account: PaperAccount) -> None:
    await _expire_approvals(session, account.id)
    positions = await _open_positions(session, account.id)
    symbols = {item.symbol for item in positions} | set(SYMBOLS)
    prices: dict[str, float] = {}
    for symbol in symbols:
        try:
            prices[symbol] = (await fetch_ticker_route(symbol)).last_price
        except Exception:  # noqa: BLE001
            continue
    await _mark_and_exit(session, account, prices)

    exec_settings = await session.get(ExecutionSettings, account.tenant_id)
    if exec_settings is not None and exec_settings.mode == "live":
        account.last_cycle_at = utcnow()
        return

    if not account.is_running or account.halted:
        account.last_cycle_at = utcnow()
        return

    metrics = await _metrics(session, account)
    if metrics["drawdown_pct"] >= MAX_DRAWDOWN_PCT:
        account.is_running = False
        account.halted = True
        account.halt_reason = f"max drawdown {metrics['drawdown_pct']:.1f}% reached"
        await _event(
            session,
            tenant_id=account.tenant_id,
            title="Paper engine halted: drawdown",
            summary=account.halt_reason,
            category="risk",
            severity="critical",
        )
        account.last_cycle_at = utcnow()
        return
    if metrics["daily_pnl_pct"] <= -MAX_DAILY_LOSS_PCT:
        account.is_running = False
        account.halted = True
        account.halt_reason = f"daily loss {metrics['daily_pnl_pct']:.1f}% reached"
        await _event(
            session,
            tenant_id=account.tenant_id,
            title="Paper engine halted: daily loss",
            summary=account.halt_reason,
            category="risk",
            severity="critical",
        )
        account.last_cycle_at = utcnow()
        return
    if len(await _open_positions(session, account.id)) >= MAX_POSITIONS:
        account.last_cycle_at = utcnow()
        return

    cycle_error: str | None = None
    for symbol in SYMBOLS:
        positions = await _open_positions(session, account.id)
        if any(item.symbol == symbol for item in positions):
            continue
        if await _pending_approval(session, account.id, symbol) is not None:
            continue
        try:
            evaluated = await _evaluate(symbol, account.timeframe)
        except Exception as exc:  # noqa: BLE001
            cycle_error = f"{symbol}: {type(exc).__name__}"
            continue
        if evaluated is None:
            continue
        candidate, candles, entry = evaluated
        if candidate.direction is None or candidate.decision is Decision.NO_TRADE:
            continue
        side = Side.LONG if candidate.direction == "long" else Side.SHORT
        metrics = await _metrics(session, account)
        plan, error = build_plan(
            candles,
            symbol=symbol,
            side=side,
            entry=entry,
            equity=metrics["equity"],
            risk_pct=_dec(account.risk_pct),
            leverage=account.leverage,
            rr=_dec(account.rr),
            confidence=candidate.confidence,
            timeframe=account.timeframe,
            reasons=candidate.reasons,
            facts=candidate.facts,
        )
        if plan is None:
            cycle_error = f"{symbol}: {error}"
            continue
        if candidate.decision is Decision.HITL:
            await _create_approval(session, account, candidate, entry, plan)
            continue
        if candidate.decision is not Decision.AUTO:
            continue
        if metrics["portfolio_heat_pct"] + _dec(account.risk_pct) > MAX_PORTFOLIO_HEAT_PCT:
            continue
        await _open_position(
            session,
            account,
            plan,
            {"source": "auto", "facts": candidate.facts, "reasons": candidate.reasons},
        )

    metrics = await _metrics(session, account)
    account.peak_equity = max(_dec(account.peak_equity), metrics["equity"])
    account.last_cycle_at = utcnow()
    account.last_error = cycle_error


async def kill_switch(
    session: AsyncSession, tenant_id: str, scope: str, confirm: bool
) -> dict[str, Any]:
    if scope == "flatten_all" and not confirm:
        return {"status": "confirmation_required", "closed": 0, "rejected": 0}
    account = await get_or_create_account(session, tenant_id)
    account.is_running = False
    now = utcnow()
    approvals_result = await session.execute(
        select(PaperApproval).where(
            PaperApproval.account_id == account.id, PaperApproval.status == "pending"
        )
    )
    rejected = 0
    for approval in approvals_result.scalars():
        approval.status = "rejected"
        approval.resolved_at = now
        rejected += 1
    closed = 0
    if scope == "flatten_all":
        for position in await _open_positions(session, account.id):
            try:
                price = (await fetch_ticker_route(position.symbol)).last_price
            except Exception:  # noqa: BLE001
                price = _dec(position.mark_price) or _dec(position.entry_price)
            await _close_position(session, account, position, price, "kill_switch")
            closed += 1
    await _event(
        session,
        tenant_id=tenant_id,
        title=f"Kill switch: {scope}",
        summary=f"Paper engine stopped; closed {closed}, rejected approvals {rejected}",
        category="risk",
        severity="critical",
    )
    await session.commit()
    return {"status": "accepted", "closed": closed, "rejected": rejected}


async def reset_account(
    session: AsyncSession, tenant_id: str, initial_equity: float = 10_000.0
) -> None:
    account = await get_or_create_account(session, tenant_id)
    await session.execute(delete(PaperTrade).where(PaperTrade.account_id == account.id))
    await session.execute(delete(PaperPosition).where(PaperPosition.account_id == account.id))
    await session.execute(delete(PaperApproval).where(PaperApproval.account_id == account.id))
    account.initial_equity = initial_equity
    account.peak_equity = initial_equity
    account.is_running = False
    account.halted = False
    account.halt_reason = ""
    account.last_cycle_at = None
    account.last_error = None
    await session.commit()
