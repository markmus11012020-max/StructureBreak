from datetime import UTC, datetime, timedelta

from structurebreak_core.models import Candle, SwingKind
from structurebreak_core.swings import atr, detect_swings

START = datetime(2025, 1, 1, tzinfo=UTC)


def make_candles(prices: list[float]) -> list[Candle]:
    candles = []
    for i, price in enumerate(prices):
        candles.append(
            Candle(
                timestamp=START + timedelta(hours=i),
                open=price,
                high=price + 1,
                low=price - 1,
                close=price,
                volume=100,
            )
        )
    return candles


def test_detect_swings_finds_high_and_low() -> None:
    prices = [10, 11, 12, 11, 10, 9, 10, 11]
    candles = make_candles(prices)
    swings = detect_swings(candles, left=1, right=1)
    highs = [s for s in swings if s.kind is SwingKind.HIGH]
    lows = [s for s in swings if s.kind is SwingKind.LOW]
    assert highs, "expected at least one swing high"
    assert lows, "expected at least one swing low"
    assert all(s.confirmed_at > s.index for s in swings)


def test_atr_is_aligned_and_positive() -> None:
    candles = make_candles([10, 11, 12, 11, 10, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18])
    values = atr(candles, period=5)
    assert len(values) == len(candles)
    assert values[-1] > 0
    assert values[4] > 0
