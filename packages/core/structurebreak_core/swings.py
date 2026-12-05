from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from .models import Candle, Swing, SwingKind


def atr(candles: Sequence[Candle], period: int = 14) -> list[float]:
    """Wilder's Average True Range, aligned with the candle list."""
    if not candles:
        return []
    true_ranges: list[float] = []
    prev_close = candles[0].close
    for candle in candles:
        tr = max(
            candle.high - candle.low,
            abs(candle.high - prev_close),
            abs(candle.low - prev_close),
        )
        true_ranges.append(tr)
        prev_close = candle.close

    out: list[float] = [0.0] * len(candles)
    if len(candles) < period:
        return out
    seed = float(np.mean(true_ranges[:period]))
    out[period - 1] = seed
    prev = seed
    for i in range(period, len(candles)):
        prev = (prev * (period - 1) + true_ranges[i]) / period
        out[i] = prev
    return out


def detect_swings(
    candles: Sequence[Candle],
    left: int = 2,
    right: int = 2,
    atr_filter: float = 0.0,
    atr_period: int = 14,
) -> list[Swing]:
    """Detect confirmed pivot swings without look-ahead.

    A pivot at index i is confirmed only after `right` closed candles. The
    returned `confirmed_at` is the index at which the signal became known.
    """
    if left < 1 or right < 1:
        raise ValueError("left and right must be >= 1")
    if len(candles) < left + right + 1:
        return []

    atr_values = atr(candles, atr_period) if atr_filter > 0 else [0.0] * len(candles)
    swings: list[Swing] = []

    for i in range(left, len(candles) - right):
        window = candles[i - left : i + right + 1]
        current = candles[i]

        is_high = current.high >= max(c.high for c in window if c is not current)
        is_low = current.low <= min(c.low for c in window if c is not current)

        if is_high and is_low:
            # Inside bar / doji: prefer the side with the larger excursion.
            if current.high - current.close >= current.close - current.low:
                is_low = False
            else:
                is_high = False

        if is_high:
            prominence = current.high - min(c.low for c in window)
            if atr_filter == 0 or prominence >= atr_values[i] * atr_filter:
                swings.append(
                    Swing(
                        index=i,
                        timestamp=current.timestamp,
                        price=current.high,
                        kind=SwingKind.HIGH,
                        confirmed_at=i + right,
                        prominence=prominence,
                    )
                )
        elif is_low:
            prominence = max(c.high for c in window) - current.low
            if atr_filter == 0 or prominence >= atr_values[i] * atr_filter:
                swings.append(
                    Swing(
                        index=i,
                        timestamp=current.timestamp,
                        price=current.low,
                        kind=SwingKind.LOW,
                        confirmed_at=i + right,
                        prominence=prominence,
                    )
                )

    swings.sort(key=lambda s: (s.confirmed_at, s.index))
    return swings
