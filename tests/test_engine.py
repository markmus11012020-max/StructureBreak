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
