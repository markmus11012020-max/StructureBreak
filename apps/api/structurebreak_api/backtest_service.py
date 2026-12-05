from __future__ import annotations

from pathlib import Path

from structurebreak_backtest import (
    BacktestConfig,
    BacktestEngine,
    BacktestResult,
    generate_structure_signals,
)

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
    return BacktestEngine(config).run(candles, signals, symbol=symbol, timeframe=timeframe)
