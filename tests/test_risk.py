import pytest
from structurebreak_core.models import Side
from structurebreak_core.risk import (
    liquidation_buffer,
    liquidation_price,
    pnl,
    position_size,
    risk_reward,
    roe,
)


def test_position_size_uses_risk_pct() -> None:
    sizing = position_size(
        equity=10_000,
        risk_pct=2.0,
        entry=100,
        stop=95,
        step_size=0.001,
        leverage=10,
        side=Side.LONG,
    )
    assert sizing.risk_amount == 200
    assert sizing.qty == pytest.approx(40)
    assert sizing.notional == pytest.approx(4000)
    assert sizing.margin == pytest.approx(400)
    assert sizing.liquidation_price == pytest.approx(90.5)


def test_liquidation_and_buffer() -> None:
    long_liq = liquidation_price(100, 10, 0.005, Side.LONG)
    short_liq = liquidation_price(100, 10, 0.005, Side.SHORT)
    assert long_liq == pytest.approx(90.5)
    assert short_liq == pytest.approx(109.5)
    assert liquidation_buffer(100, 95, long_liq, Side.LONG) == pytest.approx(4.5)
    assert liquidation_buffer(100, 105, short_liq, Side.SHORT) == pytest.approx(4.5)


def test_pnl_and_rr() -> None:
    assert pnl(100, 105, 10, Side.LONG) == pytest.approx(50)
    assert pnl(100, 95, 10, Side.SHORT) == pytest.approx(50)
    assert risk_reward(100, 95, 110) == pytest.approx(2.0)
    assert roe(50, 400) == pytest.approx(0.125)
