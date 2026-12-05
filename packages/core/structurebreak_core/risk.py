from __future__ import annotations

from dataclasses import dataclass

from .models import Side


@dataclass(frozen=True, slots=True)
class PositionSizing:
    qty: float
    notional: float
    margin: float
    risk_amount: float
    stop_distance: float
    leverage: int
    liquidation_price: float


def _floor_to_step(value: float, step: float) -> float:
    """Floor without losing an exact multiple to floating-point noise."""
    return round((value / step + 1e-9) // 1 * step, 10)


def position_size(
    equity: float,
    risk_pct: float,
    entry: float,
    stop: float,
    step_size: float = 0.001,
    leverage: int = 10,
    maintenance_margin_rate: float = 0.005,
    side: Side = Side.LONG,
    max_notional: float | None = None,
) -> PositionSizing:
    """Risk-based position size for USDM futures.

    All percentages are in percent of equity (2.0 means 2%).
    """
    if equity <= 0:
        raise ValueError("equity must be positive")
    if entry <= 0 or stop <= 0:
        raise ValueError("entry and stop must be positive")
    if step_size <= 0:
        raise ValueError("step_size must be positive")
    if leverage < 1:
        raise ValueError("leverage must be >= 1")
    if risk_pct <= 0:
        raise ValueError("risk_pct must be positive")

    stop_distance = abs(entry - stop)
    if stop_distance <= 0:
        raise ValueError("stop must differ from entry")

    risk_amount = equity * (risk_pct / 100.0)
    qty_raw = risk_amount / stop_distance
    qty = _floor_to_step(qty_raw, step_size)
    if qty <= 0:
        qty = step_size

    notional = qty * entry
    if max_notional is not None and notional > max_notional:
        qty = _floor_to_step(max_notional / entry, step_size)
        notional = qty * entry

    margin = notional / leverage
    liq = liquidation_price(
        entry=entry,
        leverage=leverage,
        maintenance_margin_rate=maintenance_margin_rate,
        side=side,
    )
    return PositionSizing(
        qty=float(qty),
        notional=float(notional),
        margin=float(margin),
        risk_amount=float(risk_amount),
        stop_distance=float(stop_distance),
        leverage=leverage,
        liquidation_price=float(liq),
    )


def liquidation_price(
    entry: float,
    leverage: int,
    maintenance_margin_rate: float = 0.005,
    side: Side = Side.LONG,
) -> float:
    """Approximate isolated-margin liquidation price.

    The exchange-provided `positionRisk` value is authoritative in live trading.
    This estimate is used for pre-trade checks and backtests.
    """
    if entry <= 0:
        raise ValueError("entry must be positive")
    if leverage < 1:
        raise ValueError("leverage must be >= 1")
    if maintenance_margin_rate < 0:
        raise ValueError("maintenance_margin_rate must be >= 0")

    if side is Side.LONG:
        price = entry * (1.0 - 1.0 / leverage + maintenance_margin_rate)
    else:
        price = entry * (1.0 + 1.0 / leverage - maintenance_margin_rate)
    return max(price, 0.0)


def liquidation_buffer(entry: float, stop: float, liq: float, side: Side) -> float:
    """Distance between the stop and the liquidation price, in price units.

    Positive means the stop is hit before liquidation. Negative means the
    position can be liquidated before the stop.
    """
    if side is Side.LONG:
        return stop - liq
    return liq - stop


def pnl(
    entry: float,
    mark: float,
    qty: float,
    side: Side,
    fees: float = 0.0,
    funding: float = 0.0,
) -> float:
    gross = (mark - entry) * qty if side is Side.LONG else (entry - mark) * qty
    return gross - fees + funding


def roe(pnl_value: float, margin: float) -> float:
    if margin <= 0:
        return 0.0
    return pnl_value / margin


def risk_reward(entry: float, stop: float, take_profit: float) -> float:
    risk = abs(entry - stop)
    if risk <= 0:
        return 0.0
    return abs(take_profit - entry) / risk
