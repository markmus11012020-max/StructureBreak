from structurebreak_core.models import Side
from structurebreak_execution.oms import OrderManager, OrderRequest


def test_build_entry_uses_risk_sizing() -> None:
    manager = OrderManager(client=object())  # build_entry is pure
    request = OrderRequest(
        symbol="BTCUSDT",
        side=Side.LONG,
        entry=100.0,
        stop=95.0,
        take_profit=110.0,
        equity=10_000,
        risk_pct=2.0,
        leverage=10,
        step_size=0.001,
    )
    params = manager.build_entry(request)
    assert params["side"] == "BUY"
    assert params["symbol"] == "BTCUSDT"
    assert params["quantity"] == 40
    assert params["newClientOrderId"].startswith("sb-")
