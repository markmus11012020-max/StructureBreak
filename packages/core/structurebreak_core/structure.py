from __future__ import annotations

from collections.abc import Sequence

from .config import StrategyConfig
from .models import (
    Candle,
    EventType,
    StructureEvent,
    StructureState,
    Swing,
    SwingKind,
    Trend,
)
from .swings import atr, detect_swings


def analyze_structure(
    candles: Sequence[Candle],
    config: StrategyConfig | None = None,
    swings: Sequence[Swing] | None = None,
) -> StructureState:
    """Build a confirmed market-structure state from closed candles.

    The algorithm is intentionally conservative: it only uses swings confirmed
    by `swing_right` closed candles, never looks ahead, and treats a wick-only
    break as a liquidity sweep rather than a BOS.
    """
    cfg = config or StrategyConfig()
    if not candles:
        return StructureState()

    if swings is None:
        swings = detect_swings(
            candles,
            left=cfg.swing_left,
            right=cfg.swing_right,
            atr_filter=cfg.swing_atr_filter,
            atr_period=cfg.atr_period,
        )

    atr_values = atr(candles, cfg.atr_period)
    state = StructureState(swings=list(swings))

    by_confirmation: dict[int, list[Swing]] = {}
    for swing in swings:
        by_confirmation.setdefault(swing.confirmed_at, []).append(swing)

    last_high: Swing | None = None
    last_low: Swing | None = None
    broken_high_level: float | None = None
    broken_low_level: float | None = None

    for i, candle in enumerate(candles):
        for swing in by_confirmation.get(i, []):
            if swing.kind is SwingKind.HIGH:
                last_high = swing
                broken_high_level = None
            else:
                last_low = swing
                broken_low_level = None

        if last_high is None and last_low is None:
            continue

        buffer = atr_values[i] * cfg.bos_buffer_atr if atr_values[i] else 0.0

        # Liquidity sweep: wick through a swing, close back inside.
        if last_high is not None and candle.high > last_high.price and candle.close < last_high.price:
            state.events.append(
                StructureEvent(
                    type=EventType.SWEEP,
                    direction=-1,
                    index=i,
                    timestamp=candle.timestamp,
                    price=candle.close,
                    level=last_high.price,
                    description="Bearish liquidity sweep above swing high",
                )
            )
        if last_low is not None and candle.low < last_low.price and candle.close > last_low.price:
            state.events.append(
                StructureEvent(
                    type=EventType.SWEEP,
                    direction=1,
                    index=i,
                    timestamp=candle.timestamp,
                    price=candle.close,
                    level=last_low.price,
                    description="Bullish liquidity sweep below swing low",
                )
            )

        if state.trend is Trend.BULL:
            if (
                last_high is not None
                and last_high.price != broken_high_level
                and candle.close > last_high.price + buffer
            ):
                event = _event(EventType.BOS, 1, i, candle, last_high.price, "Bullish BOS")
                state.events.append(event)
                state.last_bos = event
                broken_high_level = last_high.price
                state.protected_low = last_low
            if (
                state.protected_low is not None
                and candle.close < state.protected_low.price - buffer
            ):
                event = _event(
                    EventType.CHOCH, -1, i, candle, state.protected_low.price, "Bearish CHoCH"
                )
                state.events.append(event)
                state.last_choch = event
                state.trend = Trend.BEAR
                state.protected_high = last_high
                broken_low_level = state.protected_low.price
                state.protected_low = None
        elif state.trend is Trend.BEAR:
            if (
                last_low is not None
                and last_low.price != broken_low_level
                and candle.close < last_low.price - buffer
            ):
                event = _event(EventType.BOS, -1, i, candle, last_low.price, "Bearish BOS")
                state.events.append(event)
                state.last_bos = event
                broken_low_level = last_low.price
                state.protected_high = last_high
            if (
                state.protected_high is not None
                and candle.close > state.protected_high.price + buffer
            ):
                event = _event(
                    EventType.CHOCH, 1, i, candle, state.protected_high.price, "Bullish CHoCH"
                )
                state.events.append(event)
                state.last_choch = event
                state.trend = Trend.BULL
                state.protected_low = last_low
                broken_high_level = state.protected_high.price
                state.protected_high = None
        else:
            # Initial trend discovery.
            if (
                last_high is not None
                and last_high.price != broken_high_level
                and candle.close > last_high.price + buffer
            ):
                event = _event(EventType.BOS, 1, i, candle, last_high.price, "Bullish BOS")
                state.events.append(event)
                state.last_bos = event
                state.trend = Trend.BULL
                state.protected_low = last_low
                broken_high_level = last_high.price
            elif (
                last_low is not None
                and last_low.price != broken_low_level
                and candle.close < last_low.price - buffer
            ):
                event = _event(EventType.BOS, -1, i, candle, last_low.price, "Bearish BOS")
                state.events.append(event)
                state.last_bos = event
                state.trend = Trend.BEAR
                state.protected_high = last_high
                broken_low_level = last_low.price

    return state


def _event(
    event_type: EventType,
    direction: int,
    index: int,
    candle: Candle,
    level: float,
    description: str,
) -> StructureEvent:
    return StructureEvent(
        type=event_type,
        direction=direction,
        index=index,
        timestamp=candle.timestamp,
        price=candle.close,
        level=level,
        description=description,
    )
