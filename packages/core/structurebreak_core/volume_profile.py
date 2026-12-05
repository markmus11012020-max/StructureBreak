from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from .models import Candle, VolumeProfile, VolumeProfileBin, Zone
from .swings import atr


def compute_volume_profile(
    candles: Sequence[Candle],
    low: float | None = None,
    high: float | None = None,
    bins: int = 150,
    value_area: float = 0.70,
    close_weight: float = 0.0,
) -> VolumeProfile:
    """Approximate a volume profile from OHLCV candles.

    MVP mode distributes each candle's volume across its high-low range. This is
    intentionally an approximation; an aggTrades-based profile can replace it
    later without changing the public contract.
    """
    if not candles:
        raise ValueError("candles must not be empty")
    if bins < 2:
        raise ValueError("bins must be >= 2")
    if not 0.0 <= value_area <= 1.0:
        raise ValueError("value_area must be in [0, 1]")
    if not 0.0 <= close_weight <= 1.0:
        raise ValueError("close_weight must be in [0, 1]")

    zone_low = min(c.low for c in candles) if low is None else low
    zone_high = max(c.high for c in candles) if high is None else high
    if zone_high <= zone_low:
        raise ValueError("high must be greater than low")

    edges = np.linspace(zone_low, zone_high, bins + 1, dtype=float)
    width = edges[1] - edges[0]
    volumes = np.zeros(bins, dtype=float)

    for candle in candles:
        c_low = max(candle.low, zone_low)
        c_high = min(candle.high, zone_high)
        if c_high < c_low or candle.volume <= 0:
            continue

        start = int(np.floor((c_low - zone_low) / width))
        end = int(np.floor((c_high - zone_low) / width))
        start = max(0, min(start, bins - 1))
        end = max(0, min(end, bins - 1))
        if end < start:
            start, end = end, start

        if close_weight > 0:
            close_idx = int(np.floor((candle.close - zone_low) / width))
            close_idx = max(0, min(close_idx, bins - 1))
            volumes[close_idx] += candle.volume * close_weight
            remaining = candle.volume * (1.0 - close_weight)
        else:
            remaining = candle.volume

        n = end - start + 1
        volumes[start : end + 1] += remaining / n

    total = float(volumes.sum())
    if total <= 0:
        mid = (zone_low + zone_high) / 2
        return VolumeProfile(
            low=zone_low,
            high=zone_high,
            bins=[
                VolumeProfileBin(
                    price_low=float(edges[i]), price_high=float(edges[i + 1]), volume=0.0
                )
                for i in range(bins)
            ],
            poc=mid,
            vah=mid,
            val=mid,
            total_volume=0.0,
        )

    poc_idx = int(np.argmax(volumes))
    target = total * value_area

    # Expand outward from POC until the value area is covered. This guarantees
    # that POC always lies inside [VAL, VAH], which is the expected behaviour.
    low_idx = poc_idx
    high_idx = poc_idx
    accumulated = float(volumes[poc_idx])
    while accumulated < target and (low_idx > 0 or high_idx < bins - 1):
        left_volume = float(volumes[low_idx - 1]) if low_idx > 0 else -1.0
        right_volume = float(volumes[high_idx + 1]) if high_idx < bins - 1 else -1.0
        if right_volume >= left_volume:
            high_idx += 1
            accumulated += float(volumes[high_idx])
        else:
            low_idx -= 1
            accumulated += float(volumes[low_idx])

    val = float(edges[low_idx])
    vah = float(edges[high_idx + 1])
    poc = float((edges[poc_idx] + edges[poc_idx + 1]) / 2)

    mean = float(volumes.mean())
    std = float(volumes.std())
    if std > 0:
        hvn = [
            float((edges[i] + edges[i + 1]) / 2)
            for i in range(bins)
            if volumes[i] >= mean + std
        ][:12]
        lvn = [
            float((edges[i] + edges[i + 1]) / 2)
            for i in range(bins)
            if volumes[i] <= mean - 0.5 * std
        ][:12]
    else:
        hvn = []
        lvn = []

    return VolumeProfile(
        low=zone_low,
        high=zone_high,
        bins=[
            VolumeProfileBin(
                price_low=float(edges[i]), price_high=float(edges[i + 1]), volume=float(volumes[i])
            )
            for i in range(bins)
        ],
        poc=poc,
        vah=vah,
        val=val,
        total_volume=total,
        hvn=hvn,
        lvn=lvn,
    )


def detect_consolidation_zones(
    candles: Sequence[Candle],
    min_zone_bars: int = 20,
    max_zone_range_atr: float = 1.5,
    atr_period: int = 14,
    window_bars: int = 40,
) -> list[Zone]:
    """Detect range/consolidation zones from closed candles.

    A zone is a window whose total range is compressed relative to ATR and whose
    duration is at least `min_zone_bars`. Adjacent/overlapping windows are merged.
    """
    if min_zone_bars < 3:
        raise ValueError("min_zone_bars must be >= 3")
    if len(candles) < min_zone_bars:
        return []

    atr_values = atr(candles, atr_period)
    window = max(window_bars, min_zone_bars)
    step = max(1, min_zone_bars // 2)
    raw: list[Zone] = []

    for start in range(0, len(candles) - min_zone_bars + 1, step):
        end = min(start + window, len(candles))
        segment = candles[start:end]
        if len(segment) < min_zone_bars:
            continue
        high = max(c.high for c in segment)
        low = min(c.low for c in segment)
        range_size = high - low
        if range_size <= 0:
            continue
        atr_slice = [a for a in atr_values[start:end] if a > 0]
        if not atr_slice:
            continue
        atr_mean = float(np.mean(atr_slice))
        if range_size > atr_mean * max_zone_range_atr:
            continue

        tolerance = range_size * 0.10
        touches = sum(
            1
            for c in segment
            if c.high >= high - tolerance or c.low <= low + tolerance
        )
        if touches < 2:
            continue

        raw.append(
            Zone(
                kind="consolidation",
                start_index=start,
                end_index=end - 1,
                start_time=segment[0].timestamp,
                end_time=segment[-1].timestamp,
                low=low,
                high=high,
                touches=touches,
                volume=float(sum(c.volume for c in segment)),
            )
        )

    if not raw:
        return []

    merged: list[Zone] = []
    for zone in raw:
        if not merged:
            merged.append(zone)
            continue
        last = merged[-1]
        overlap = zone.start_index <= last.end_index + 2
        price_overlap = zone.low <= last.high and zone.high >= last.low
        if overlap and price_overlap:
            merged[-1] = Zone(
                kind="consolidation",
                start_index=last.start_index,
                end_index=max(last.end_index, zone.end_index),
                start_time=last.start_time,
                end_time=zone.end_time,
                low=min(last.low, zone.low),
                high=max(last.high, zone.high),
                touches=max(last.touches, zone.touches),
                volume=max(last.volume, zone.volume),
            )
        else:
            merged.append(zone)
    return merged


def zone_volume_profile(
    candles: Sequence[Candle],
    zone: Zone,
    bins: int = 150,
    value_area: float = 0.70,
    close_weight: float = 0.0,
) -> VolumeProfile:
    segment = candles[zone.start_index : zone.end_index + 1]
    if not segment:
        raise ValueError("zone has no candles")
    return compute_volume_profile(
        segment,
        low=zone.low,
        high=zone.high,
        bins=bins,
        value_area=value_area,
        close_weight=close_weight,
    )
