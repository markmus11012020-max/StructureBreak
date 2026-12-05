from structurebreak_api.demo import demo_candles
from structurebreak_api.paper_service import build_plan
from structurebreak_core import Side


def test_paper_plan_sizes_short_risk() -> None:
    candles = demo_candles("BTCUSDT")
    entry = candles[-1].close
    plan, error = build_plan(
        candles,
        symbol="BTCUSDT",
        side=Side.SHORT,
        entry=entry,
        equity=10_000,
        risk_pct=2,
        leverage=10,
        rr=2,
        confidence=0.82,
        timeframe="1h",
        reasons=["test"],
        facts={},
    )
    assert error == ""
    assert plan is not None
    assert plan.stop > entry
    assert plan.take_profit < entry
    assert plan.qty > 0
    assert plan.margin <= 10_000 * 0.4
    assert plan.liquidation_price > entry
    assert abs(plan.take_profit - entry) / abs(plan.stop - entry) == 2.0


def test_paper_plan_rejects_absurd_stop() -> None:
    candles = demo_candles("BTCUSDT")
    entry = candles[-1].close
    plan, error = build_plan(
        candles,
        symbol="BTCUSDT",
        side=Side.LONG,
        entry=entry * 2,
        equity=10_000,
        risk_pct=2,
        leverage=10,
        rr=2,
        confidence=0.82,
        timeframe="1h",
        reasons=[],
        facts={},
    )
    assert plan is None
    assert error
