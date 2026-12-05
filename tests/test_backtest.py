from datetime import UTC, datetime, timedelta

from structurebreak_backtest.engine import BacktestEngine
from structurebreak_backtest.models import BacktestConfig, FundingEvent, Signal
from structurebreak_core.models import Candle, Side

START = datetime(2025, 1, 1, tzinfo=UTC)


def candle(i: int, open_: float, high: float, low: float, close: float) -> Candle:
    return Candle(
        timestamp=START + timedelta(hours=i),
        open=open_,
        high=high,
        low=low,
        close=close,
        volume=100,
    )


def test_long_take_profit_2_and_partials() -> None:
    candles = [
        candle(0, 100, 101, 99, 100),
        candle(1, 100, 111, 99, 110),
        candle(2, 110, 116, 109, 115),
    ]
    signal = Signal(
        symbol="BTCUSDT",
        direction=Side.LONG,
        entry_index=1,
        timestamp=candles[1].timestamp,
        entry_price=100,
        stop_price=95,
        tp1_price=110,
        tp2_price=115,
    )
    result = BacktestEngine(BacktestConfig()).run(candles, [signal], symbol="BTCUSDT")
    assert len(result.trades) == 1
    trade = result.trades[0]
    assert trade.exit_reason == "take_profit_2"
    assert trade.pnl > 0
    assert len(trade.partials) == 2
    assert trade.partials[1]["qty"] > 0


def test_stop_loss_is_negative_r() -> None:
    candles = [
        candle(0, 100, 101, 99, 100),
        candle(1, 100, 101, 94, 95),
    ]
    signal = Signal(
        symbol="BTCUSDT",
        direction=Side.LONG,
        entry_index=1,
        timestamp=candles[1].timestamp,
        entry_price=100,
        stop_price=95,
        tp1_price=110,
        tp2_price=115,
    )
    result = BacktestEngine(BacktestConfig()).run(candles, [signal], symbol="BTCUSDT")
    trade = result.trades[0]
    assert trade.exit_reason == "stop_loss"
    assert trade.pnl < 0
    assert trade.r_multiple < 0


def test_pessimistic_intrabar_stop_wins() -> None:
    candles = [
        candle(0, 100, 101, 99, 100),
        candle(1, 100, 111, 94, 105),
    ]
    signal = Signal(
        symbol="BTCUSDT",
        direction=Side.LONG,
        entry_index=1,
        timestamp=candles[1].timestamp,
        entry_price=100,
        stop_price=95,
        tp1_price=110,
        tp2_price=115,
    )
    result = BacktestEngine(BacktestConfig(intrabar_pessimistic=True)).run(
        candles, [signal], symbol="BTCUSDT"
    )
    trade = result.trades[0]
    assert trade.exit_reason in {"stop_loss", "breakeven"}
    assert trade.pnl < 0


def test_funding_is_charged_to_long() -> None:
    candles = [
        candle(0, 100, 100, 100, 100),
        candle(1, 100, 100, 100, 100),
        candle(2, 100, 100, 100, 100),
        candle(3, 100, 100, 100, 100),
    ]
    signal = Signal(
        symbol="BTCUSDT",
        direction=Side.LONG,
        entry_index=1,
        timestamp=candles[1].timestamp,
        entry_price=100,
        stop_price=90,
        tp1_price=200,
        tp2_price=250,
    )
    funding = [FundingEvent(timestamp=candles[2].timestamp, rate=0.001, interval_hours=8)]
    config = BacktestConfig(taker_fee_bps=0, slippage_bps=0)
    without = BacktestEngine(config).run(candles, [signal], symbol="BTCUSDT")
    with_funding = BacktestEngine(config).run(
        candles, [signal], symbol="BTCUSDT", funding_events=funding
    )
    assert without.trades[0].funding == 0
    assert with_funding.trades[0].funding < 0
    assert with_funding.trades[0].pnl < without.trades[0].pnl
