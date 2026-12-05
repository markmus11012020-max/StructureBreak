from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from structurebreak_api.data_service import load_candles

from structurebreak_backtest.engine import BacktestEngine, generate_structure_signals
from structurebreak_backtest.models import BacktestConfig


def main() -> None:
    parser = argparse.ArgumentParser(description="StructureBreak baseline backtest")
    parser.add_argument("--symbol", default="BTCUSDT")
    parser.add_argument("--timeframe", default="1h")
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--start", default=None)
    parser.add_argument("--end", default=None)
    parser.add_argument("--risk", type=float, default=2.0)
    parser.add_argument("--equity", type=float, default=10_000.0)
    args = parser.parse_args()

    candles = load_candles(
        Path(args.data_dir),
        args.symbol,
        args.timeframe,
        start=args.start,
        end=args.end,
    )
    if not candles:
        raise SystemExit("no candles; download data first")
    config = BacktestConfig(initial_equity=args.equity, risk_pct=args.risk)
    signals = generate_structure_signals(candles, args.symbol, backtest=config)
    result = BacktestEngine(config).run(
        candles, signals, symbol=args.symbol, timeframe=args.timeframe
    )
    payload = asdict(result)
    payload["trades"] = payload["trades"][:20]
    print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
