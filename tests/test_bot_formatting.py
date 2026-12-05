from structurebreak_notifier.formatting import (
    format_approvals,
    format_positions,
    format_status,
)


def test_format_status() -> None:
    text = format_status(
        {"status": "ok", "environment": "dev", "database": True, "llm_configured": False},
        {
            "equity": 10000,
            "daily_pnl_pct": 1.25,
            "portfolio_heat_pct": 2.0,
            "max_portfolio_heat_pct": 10.0,
            "leverage_default": 10,
        },
    )
    assert "StructureBreak" in text
    assert "daily PnL: +1.25%" in text
    assert "LLM: off" in text


def test_format_positions_and_approvals() -> None:
    assert "нет" in format_positions([]).lower()
    text = format_positions(
        [
            {
                "symbol": "BTCUSDT",
                "side": "long",
                "qty": 0.1,
                "entry_price": 90000,
                "unrealized_pnl": 120,
                "unrealized_pnl_pct": 1.2,
                "liquidation_price": 81000,
            }
        ]
    )
    assert "BTCUSDT LONG" in text
    assert "liq 81000" in text
    approvals = format_approvals(
        [{"id": "1234567890", "action": "approve_entry", "reason": "conflict"}]
    )
    assert "approve_entry" in approvals
