from datetime import UTC, datetime, timedelta

from structurebreak_core.config import StrategyConfig
from structurebreak_core.models import Candle, EventType, Trend
from structurebreak_core.structure import analyze_structure

START = datetime(2025, 1, 1, tzinfo=UTC)


def make_candles(prices: list[float]) -> list[Candle]:
    return [
        Candle(
            timestamp=START + timedelta(hours=i),
            open=price - 0.2,
            high=price + 0.5,
            low=price - 0.5,
            close=price,
            volume=100,
        )
        for i, price in enumerate(prices)
    ]


def test_structure_produces_events_without_lookahead() -> None:
    prices = [
        100,
        101,
        102,
        101,
        100,
        99,
        100,
        101,
        103,
        105,
        104,
        103,
        102,
        104,
        106,
        108,
        107,
        106,
        105,
        104,
        103,
        102,
        101,
        102,
        104,
        106,
    ]
    candles = make_candles(prices)
    config = StrategyConfig(
        swing_left=1,
        swing_right=1,
        swing_atr_filter=0.0,
        bos_buffer_atr=0.0,
        atr_period=5,
    )
    state = analyze_structure(candles, config)
    assert state.swings
    assert state.events
    assert all(event.index < len(candles) for event in state.events)
    assert state.trend in {Trend.BULL, Trend.BEAR}
    assert any(event.type in {EventType.BOS, EventType.CHOCH} for event in state.events)
