from __future__ import annotations

from pathlib import Path

from structurebreak_backtest import (
    BacktestConfig,
    BacktestEngine,
    BacktestResult,
    FundingEvent,
    generate_structure_signals,
)
from structurebreak_data import read_funding

from .data_service import load_candles


def run_local_backtest(
    data_dir: Path,
    symbol: str,
    timeframe: str,
    *,
    start: str | None = None,
    end: str | None = None,
    initial_equity: float = 10_000.0,
    risk_pct: float = 2.0,
    leverage: int = 10,
) -> BacktestResult | None:
    candles = load_candles(data_dir, symbol, timeframe, start=start, end=end)
    if not candles:
        return None
    config = BacktestConfig(
        initial_equity=initial_equity,
        risk_pct=risk_pct,
        leverage=leverage,
    )
    signals = generate_structure_signals(candles, symbol, backtest=config)
    funding_frame = read_funding(data_dir, symbol, start=start, end=end)
    funding_events = [
        FundingEvent(
            timestamp=row.timestamp.to_pydatetime(),
            rate=float(row.funding_rate),
            interval_hours=int(row.funding_interval_hours),
        )
        for row in funding_frame.itertuples(index=False)
    ]
    return BacktestEngine(config).run(
        candles,
        signals,
        symbol=symbol,
        timeframe=timeframe,
        funding_events=funding_events,
    )
