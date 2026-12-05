from datetime import UTC, datetime, timedelta

from structurebreak_core.models import Candle
from structurebreak_core.volume_profile import (
    compute_volume_profile,
    detect_consolidation_zones,
    zone_volume_profile,
)

START = datetime(2025, 1, 1, tzinfo=UTC)


def candle(i: int, low: float, high: float, close: float, volume: float = 100) -> Candle:
    return Candle(
        timestamp=START + timedelta(minutes=i),
        open=close,
        high=high,
        low=low,
        close=close,
        volume=volume,
    )


def test_volume_profile_basic_shape_and_value_area() -> None:
    candles = [candle(0, 100, 110, 105, 100), candle(1, 100, 110, 106, 100)]
    profile = compute_volume_profile(candles, low=100, high=110, bins=10)
    assert len(profile.bins) == 10
    assert profile.total_volume == 200
    assert profile.val <= profile.poc <= profile.vah
    assert profile.vah > profile.val


def test_close_weight_moves_poc_to_close() -> None:
    candles = [
        candle(0, 100, 110, 101, 100),
        candle(1, 100, 110, 109, 100),
    ]
    uniform = compute_volume_profile(candles, low=100, high=110, bins=10, close_weight=0.0)
    weighted = compute_volume_profile(candles, low=100, high=110, bins=10, close_weight=1.0)
    assert len(uniform.bins) == 10
    assert weighted.poc in {101.5, 108.5}


def test_detect_consolidation_and_profile() -> None:
    candles = []
    for i in range(60):
        # A tight range with a small oscillation.
        low = 100 + (i % 3) * 0.2
        high = 104 - (i % 3) * 0.2
        candles.append(candle(i, low, high, (low + high) / 2, 100))
    zones = detect_consolidation_zones(
        candles, min_zone_bars=20, max_zone_range_atr=10.0, window_bars=30
    )
    assert zones
    profile = zone_volume_profile(candles, zones[0], bins=20)
    assert profile.total_volume > 0
    assert profile.val <= profile.poc <= profile.vah
