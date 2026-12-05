from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
from structurebreak_core import (
    Candle,
    Side,
    compute_volume_profile,
    detect_consolidation_zones,
    liquidation_price,
    pnl,
    zone_volume_profile,
)

from .schemas import PositionOut, ZoneOut

_SYMBOLS = {
    "BTCUSDT": ("Биткоин / USDT", 90_000.0),
    "PAXGUSDT": ("PAX Gold / USDT", 3_700.0),
}


def symbol_list() -> list[dict[str, str]]:
    return [
        {"symbol": symbol, "name": name, "kind": "usdm_perpetual"}
        for symbol, (name, _) in _SYMBOLS.items()
    ]


def _seed(symbol: str) -> int:
    return sum(ord(char) for char in symbol) + 17


def demo_candles(symbol: str, limit: int = 420) -> list[Candle]:
    """Deterministic synthetic candles for the UI demo.

    This is not market data. It exists so the cockpit and the volume-profile
    visualisation can be developed before the historical downloader runs.
    """
    if symbol not in _SYMBOLS:
        raise KeyError(symbol)
    base = _SYMBOLS[symbol][1]
    rng = np.random.default_rng(_seed(symbol))
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    start = now - timedelta(hours=limit)
    price = base
    candles: list[Candle] = []

    for i in range(limit):
        # A long, tight consolidation in the middle of the series.
        consolidation = 120 <= i < 250
        if consolidation:
            drift = 0.0
            vol = 0.000025
            wave = np.sin(i / 5.0) * 0.000015
            base_wick = 0.000005
        else:
            drift = 0.00003
            vol = 0.0011
            wave = 0.0
            base_wick = 0.00002

        open_price = price
        price = price * (1.0 + drift + wave + float(rng.normal(0, vol)))
        close = price
        wick = abs(float(rng.normal(0, vol))) * 0.8 + base_wick
        high = max(open_price, close) * (1.0 + wick)
        low = min(open_price, close) * (1.0 - wick)
        volume = 1800.0 if consolidation else 900.0 + float(rng.random() * 600.0)
        candles.append(
            Candle(
                timestamp=start + timedelta(hours=i),
                open=float(open_price),
                high=float(high),
                low=float(low),
                close=float(close),
                volume=volume,
            )
        )
    return candles


def demo_zones(symbol: str, timeframe: str = "1h") -> list[ZoneOut]:
    candles = demo_candles(symbol)
    zones = detect_consolidation_zones(
        candles,
        min_zone_bars=20,
        max_zone_range_atr=2.0,
        window_bars=40,
    )
    result: list[ZoneOut] = []
    for zone in zones[-8:]:
        profile = zone_volume_profile(candles, zone, bins=48)
        result.append(ZoneOut.from_zone(zone, profile))
    return result


def demo_position(symbol: str = "BTCUSDT") -> PositionOut:
    candles = demo_candles(symbol)
    mark = candles[-1].close
    entry = mark * 0.985
    leverage = 10
    qty = round((10_000 * 0.02 / abs(entry - mark * 0.97)), 3)
    liq = liquidation_price(entry, leverage, 0.005, Side.LONG)
    unrealized = pnl(entry, mark, qty, Side.LONG)
    margin = entry * qty / leverage
    return PositionOut(
        id="demo-position",
        symbol=symbol,
        side="long",
        qty=qty,
        entry_price=round(entry, 2),
        mark_price=round(mark, 2),
        liquidation_price=round(liq, 2),
        leverage=leverage,
        unrealized_pnl=round(unrealized, 2),
        unrealized_pnl_pct=round(unrealized / margin * 100, 2) if margin else 0.0,
        funding=round(-abs(unrealized) * 0.02, 2),
        margin=round(margin, 2),
        distance_to_liq_pct=round(abs(mark - liq) / mark * 100, 2),
        is_demo=True,
    )


def demo_facts(symbol: str = "BTCUSDT") -> dict:
    candles = demo_candles(symbol)
    mark = candles[-1].close
    zones = demo_zones(symbol)
    profile = compute_volume_profile(candles[-80:], bins=48)
    return {
        "symbol": symbol,
        "mark_price": round(mark, 2),
        "zones": len(zones),
        "poc": round(profile.poc, 2),
        "vah": round(profile.vah, 2),
        "val": round(profile.val, 2),
        "last_zone": zones[-1].model_dump() if zones else None,
    }
