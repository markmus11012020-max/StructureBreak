from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from structurebreak_core.models import Side


@dataclass
class BacktestConfig:
    initial_equity: float = 10_000.0
    risk_pct: float = 2.0
    leverage: int = 10
    maker_fee_bps: float = 2.0
    taker_fee_bps: float = 5.0
    slippage_bps: float = 2.0
    step_size: float = 0.001
    max_positions: int = 1
    intrabar_pessimistic: bool = True
    move_to_be_after_tp1: bool = True
    allow_short: bool = True
    partial_tp1_pct: float = 0.5
    tp1_rr: float = 2.0
    tp2_rr: float = 3.0
    max_drawdown_pct: float = 20.0
    max_daily_loss_pct: float = 10.0


@dataclass(frozen=True)
class FundingEvent:
    timestamp: datetime
    rate: float
    interval_hours: int = 8


@dataclass
class Signal:
    symbol: str
    direction: Side
    entry_index: int
    timestamp: datetime
    entry_price: float
    stop_price: float
    tp1_price: float
    tp2_price: float
    reason: str = ""
    signal_index: int = 0


@dataclass
class Trade:
    symbol: str
    side: Side
    entry_time: datetime
    exit_time: datetime
    entry_price: float
    exit_price: float
    qty: float
    pnl: float
    pnl_pct: float
    r_multiple: float
    exit_reason: str
    fees: float
    funding: float = 0.0
    mae_r: float = 0.0
    mfe_r: float = 0.0
    partials: list[dict] = field(default_factory=list)


@dataclass
class BacktestResult:
    symbol: str
    timeframe: str
    start: datetime | None
    end: datetime | None
    initial_equity: float
    final_equity: float
    net_pnl: float
    roi_pct: float
    max_drawdown_pct: float
    win_rate: float
    profit_factor: float
    expectancy: float
    avg_r: float
    trades: list[Trade] = field(default_factory=list)
    equity_curve: list[dict] = field(default_factory=list)
    halted: bool = False
    halt_reason: str = ""
