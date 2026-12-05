from structurebreak_api.demo import demo_candles
from structurebreak_core.models import Decision
from structurebreak_engine import StrategyEngine


def test_engine_returns_deterministic_candidate() -> None:
    candles = demo_candles("BTCUSDT")
    engine = StrategyEngine()
    candidate = engine.evaluate(candles, "BTCUSDT", "1h")
    assert candidate.decision in {Decision.AUTO, Decision.HITL, Decision.NO_TRADE}
    assert 0.0 <= candidate.confidence <= 1.0
    assert candidate.facts["symbol"] == "BTCUSDT"
    assert candidate.facts["zones"] >= 1
    assert candidate.facts["profile"] is not None


def test_engine_always_exposes_market_profile() -> None:
    from datetime import UTC, datetime, timedelta

    from structurebreak_core import Candle

    start = datetime(2026, 1, 1, tzinfo=UTC)
    candles = []
    price = 100.0
    for index in range(320):
        price *= 1.002
        candles.append(
            Candle(
                timestamp=start + timedelta(hours=index),
                open=price * 0.999,
                high=price * 1.001,
                low=price * 0.998,
                close=price,
                volume=10.0,
            )
        )
    candidate = StrategyEngine().evaluate(candles, "BTCUSDT", "1h")
    assert candidate.facts["profile"] is not None
    assert candidate.facts["profile_source"] in {"active_zone", "recent_range"}
    assert candidate.facts["profile"]["poc"] > 0
