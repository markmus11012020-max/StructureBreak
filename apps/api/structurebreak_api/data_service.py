from __future__ import annotations

from pathlib import Path

import pandas as pd
from structurebreak_core import (
    Candle,
    StrategyConfig,
    detect_consolidation_zones,
    zone_volume_profile,
)
from structurebreak_data import read_klines

from .schemas import DataCoverageOut, ZoneOut


def load_candles(
    data_dir: Path,
    symbol: str,
    timeframe: str,
    *,
    start: str | None = None,
    end: str | None = None,
    limit: int | None = None,
) -> list[Candle]:
    frame = read_klines(data_dir, symbol, timeframe, start=start, end=end)
    if frame.empty:
        return []
    if limit is not None:
        frame = frame.tail(limit)
    return [
        Candle(
            timestamp=row.timestamp.to_pydatetime(),
            open=float(row.open),
            high=float(row.high),
            low=float(row.low),
            close=float(row.close),
            volume=float(row.volume),
        )
        for row in frame.itertuples(index=False)
    ]


def real_zones(
    data_dir: Path,
    symbol: str,
    timeframe: str,
    *,
    start: str | None = None,
    end: str | None = None,
    limit_zones: int = 8,
    config: StrategyConfig | None = None,
) -> list[ZoneOut]:
    cfg = config or StrategyConfig()
    candles = load_candles(data_dir, symbol, timeframe, start=start, end=end)
    if not candles:
        return []
    zones = detect_consolidation_zones(
        candles,
        min_zone_bars=cfg.volume_profile.min_zone_bars,
        max_zone_range_atr=cfg.volume_profile.max_zone_range_atr,
    )
    result: list[ZoneOut] = []
    for zone in zones[-limit_zones:]:
        profile = zone_volume_profile(
            candles,
            zone,
            bins=cfg.volume_profile.bins,
            value_area=cfg.volume_profile.value_area,
            close_weight=cfg.volume_profile.close_weight,
        )
        result.append(ZoneOut.from_zone(zone, profile))
    return result


def coverage(data_dir: Path) -> list[DataCoverageOut]:
    root = Path(data_dir) / "klines"
    if not root.exists():
        return []
    items: list[DataCoverageOut] = []
    for symbol_dir in sorted(root.iterdir()):
        if not symbol_dir.is_dir():
            continue
        for tf_dir in sorted(symbol_dir.iterdir()):
            if not tf_dir.is_dir():
                continue
            files = sorted(tf_dir.glob("*/*.parquet"))
            if not files:
                continue
            frames = [pd.read_parquet(path, columns=["timestamp"]) for path in files]
            frame = pd.concat(frames, ignore_index=True)
            timestamps = pd.to_datetime(frame["timestamp"], utc=True)
            items.append(
                DataCoverageOut(
                    symbol=symbol_dir.name,
                    timeframe=tf_dir.name,
                    files=len(files),
                    rows=len(timestamps),
                    start=timestamps.min().to_pydatetime(),
                    end=timestamps.max().to_pydatetime(),
                )
            )
    return items
