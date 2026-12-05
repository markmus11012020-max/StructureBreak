from __future__ import annotations

from collections.abc import Sequence

from structurebreak_core import (
    Candle,
    EventType,
    Side,
    StrategyConfig,
    SwingKind,
    analyze_structure,
    atr,
    position_size,
)

from .models import BacktestConfig, BacktestResult, FundingEvent, Signal, Trade


def generate_structure_signals(
    candles: Sequence[Candle],
    symbol: str,
    *,
    strategy: StrategyConfig | None = None,
    backtest: BacktestConfig | None = None,
) -> list[Signal]:
    """Generate baseline BOS/CHoCH signals.

    This is deliberately a baseline: it uses the confirmed structure event and
    the latest confirmed swing for the stop. POI/FVG/volume-profile confluence
    will be layered on top in the next increment.
    """
    cfg = strategy or StrategyConfig()
    bt = backtest or BacktestConfig()
    if len(candles) < 20:
        return []
    state = analyze_structure(candles, cfg)
    atr_values = atr(candles, cfg.atr_period)
    signals: list[Signal] = []

    for event in state.events:
        if event.type is EventType.SWEEP:
            continue
        entry_index = event.index + 1
        if entry_index >= len(candles):
            continue
        direction = Side.LONG if event.direction > 0 else Side.SHORT
        if direction is Side.SHORT and not bt.allow_short:
            continue

        swings = [
            swing
            for swing in state.swings
            if swing.confirmed_at <= event.index and swing.index < event.index
        ]
        if direction is Side.LONG:
            candidates = [swing for swing in swings if swing.kind is SwingKind.LOW]
            if not candidates:
                continue
            stop_swing = max(candidates, key=lambda swing: swing.index)
            stop = stop_swing.price - atr_values[event.index] * cfg.sl_buffer_atr
        else:
            candidates = [swing for swing in swings if swing.kind is SwingKind.HIGH]
            if not candidates:
                continue
            stop_swing = max(candidates, key=lambda swing: swing.index)
            stop = stop_swing.price + atr_values[event.index] * cfg.sl_buffer_atr

        entry = candles[entry_index].open
        risk = abs(entry - stop)
        if risk <= 0:
            continue
        if direction is Side.LONG and stop >= entry:
            continue
        if direction is Side.SHORT and stop <= entry:
            continue

        tp1 = entry + (risk * bt.tp1_rr if direction is Side.LONG else -risk * bt.tp1_rr)
        tp2 = entry + (risk * bt.tp2_rr if direction is Side.LONG else -risk * bt.tp2_rr)
        signals.append(
            Signal(
                symbol=symbol,
                direction=direction,
                entry_index=entry_index,
                timestamp=candles[entry_index].timestamp,
                entry_price=entry,
                stop_price=stop,
                tp1_price=tp1,
                tp2_price=tp2,
                reason=event.description,
                signal_index=event.index,
            )
        )
    return signals


class BacktestEngine:
    def __init__(self, config: BacktestConfig | None = None) -> None:
        self.config = config or BacktestConfig()

    def run(
        self,
        candles: Sequence[Candle],
        signals: Sequence[Signal],
        *,
        symbol: str,
        timeframe: str = "1h",
        funding_events: Sequence[FundingEvent] | None = None,
    ) -> BacktestResult:
        if not candles:
            raise ValueError("candles must not be empty")
        equity = self.config.initial_equity
        trades: list[Trade] = []
        equity_curve: list[dict] = []
        last_exit_index = -1
        peak = equity
        max_dd = 0.0
        halted = False
        halt_reason = ""

        for signal in sorted(signals, key=lambda item: item.entry_index):
            if signal.entry_index <= last_exit_index:
                continue
            current_dd = (peak - equity) / peak * 100 if peak else 0.0
            if current_dd >= self.config.max_drawdown_pct:
                halted = True
                halt_reason = (
                    f"max drawdown {current_dd:.2f}% >= {self.config.max_drawdown_pct:.2f}%"
                )
                break
            trade = self._simulate(signal, candles, equity, funding_events)
            if trade is None:
                continue
            equity += trade.pnl
            trades.append(trade)
            peak = max(peak, equity)
            drawdown = (peak - equity) / peak * 100 if peak else 0.0
            max_dd = max(max_dd, drawdown)
            equity_curve.append(
                {"time": trade.exit_time.isoformat(), "equity": round(equity, 2)}
            )
            last_exit_index = self._exit_index(trade, candles, signal.entry_index)

        final_equity = equity
        net_pnl = final_equity - self.config.initial_equity
        roi = net_pnl / self.config.initial_equity * 100

        wins = [trade for trade in trades if trade.pnl > 0]
        losses = [trade for trade in trades if trade.pnl < 0]
        gross_profit = sum(trade.pnl for trade in wins)
        gross_loss = abs(sum(trade.pnl for trade in losses))
        if gross_loss > 0:
            profit_factor = gross_profit / gross_loss
        else:
            profit_factor = 999.0 if gross_profit > 0 else 0.0

        return BacktestResult(
            symbol=symbol,
            timeframe=timeframe,
            start=candles[0].timestamp,
            end=candles[-1].timestamp,
            initial_equity=self.config.initial_equity,
            final_equity=round(final_equity, 2),
            net_pnl=round(net_pnl, 2),
            roi_pct=round(roi, 2),
            max_drawdown_pct=round(max_dd, 2),
            win_rate=round(len(wins) / len(trades) * 100, 2) if trades else 0.0,
            profit_factor=round(profit_factor, 3),
            expectancy=round(net_pnl / len(trades), 2) if trades else 0.0,
            avg_r=round(sum(trade.r_multiple for trade in trades) / len(trades), 3)
            if trades
            else 0.0,
            trades=trades,
            equity_curve=equity_curve,
            halted=halted,
            halt_reason=halt_reason,
        )

    def _exit_index(self, trade: Trade, candles: Sequence[Candle], start: int) -> int:
        for index in range(start, len(candles)):
            if candles[index].timestamp >= trade.exit_time:
                return index
        return len(candles) - 1

    def _simulate(
        self,
        signal: Signal,
        candles: Sequence[Candle],
        equity: float,
        funding_events: Sequence[FundingEvent] | None = None,
    ) -> Trade | None:
        cfg = self.config
        side = signal.direction
        slip = cfg.slippage_bps / 10_000.0
        fee_rate = cfg.taker_fee_bps / 10_000.0
        raw_entry = candles[signal.entry_index].open
        entry = raw_entry * (1 + slip) if side is Side.LONG else raw_entry * (1 - slip)
        sizing = position_size(
            equity=equity,
            risk_pct=cfg.risk_pct,
            entry=entry,
            stop=signal.stop_price,
            step_size=cfg.step_size,
            leverage=cfg.leverage,
            side=side,
        )
        qty = sizing.qty
        if qty <= 0:
            return None

        remaining = qty
        realized = 0.0
        fees = entry * qty * fee_rate
        stop = signal.stop_price
        tp1_done = False
        tp2_done = False
        partials: list[dict] = []
        mae_r = 0.0
        mfe_r = 0.0
        funding_total = 0.0
        risk_per_unit = abs(entry - signal.stop_price)
        exit_time = candles[-1].timestamp
        exit_price = candles[-1].close
        exit_reason = "end_of_data"

        events = sorted(funding_events or [], key=lambda event: event.timestamp)
        funding_index = 0
        entry_time = candles[signal.entry_index].timestamp
        while funding_index < len(events) and events[funding_index].timestamp < entry_time:
            funding_index += 1

        for index in range(signal.entry_index, len(candles)):
            candle = candles[index]

            # Funding is charged when the funding timestamp is reached. Apply it
            # before intrabar exits (conservative for a paying side).
            while funding_index < len(events) and events[funding_index].timestamp <= candle.timestamp:
                event = events[funding_index]
                direction = 1.0 if side is Side.LONG else -1.0
                funding_total -= direction * event.rate * entry * remaining
                funding_index += 1
            if side is Side.LONG:
                adverse = (candle.low - entry) / risk_per_unit
                favorable = (candle.high - entry) / risk_per_unit
            else:
                adverse = (entry - candle.high) / risk_per_unit
                favorable = (entry - candle.low) / risk_per_unit
            mae_r = min(mae_r, adverse)
            mfe_r = max(mfe_r, favorable)

            hit_stop = candle.low <= stop if side is Side.LONG else candle.high >= stop
            hit_tp1 = candle.high >= signal.tp1_price if side is Side.LONG else candle.low <= signal.tp1_price
            hit_tp2 = candle.high >= signal.tp2_price if side is Side.LONG else candle.low <= signal.tp2_price

            if cfg.intrabar_pessimistic and hit_stop and (hit_tp1 or hit_tp2):
                exit_price = stop * (1 - slip) if side is Side.LONG else stop * (1 + slip)
                realized += self._piece_pnl(side, entry, exit_price, remaining)
                fees += exit_price * remaining * fee_rate
                exit_time = candle.timestamp
                exit_reason = "breakeven" if tp1_done else "stop_loss"
                remaining = 0.0
                break

            if hit_stop:
                exit_price = stop * (1 - slip) if side is Side.LONG else stop * (1 + slip)
                realized += self._piece_pnl(side, entry, exit_price, remaining)
                fees += exit_price * remaining * fee_rate
                exit_time = candle.timestamp
                exit_reason = "breakeven" if tp1_done else "stop_loss"
                remaining = 0.0
                break

            if hit_tp1 and not tp1_done:
                close_qty = qty * cfg.partial_tp1_pct
                realized += self._piece_pnl(side, entry, signal.tp1_price, close_qty)
                fees += signal.tp1_price * close_qty * fee_rate
                remaining -= close_qty
                tp1_done = True
                partials.append(
                    {"price": signal.tp1_price, "qty": round(close_qty, 8), "reason": "tp1"}
                )
                if cfg.move_to_be_after_tp1:
                    stop = entry

            if hit_tp2 and tp1_done and not tp2_done:
                close_qty = remaining
                realized += self._piece_pnl(side, entry, signal.tp2_price, close_qty)
                fees += signal.tp2_price * close_qty * fee_rate
                remaining = 0.0
                tp2_done = True
                exit_price = signal.tp2_price
                exit_time = candle.timestamp
                exit_reason = "take_profit_2"
                partials.append(
                    {"price": signal.tp2_price, "qty": round(close_qty, 8), "reason": "tp2"}
                )
                break

            # If price closes beyond TP2 without the intrabar branch, close.
            if tp1_done and remaining > 0:
                beyond = candle.close >= signal.tp2_price if side is Side.LONG else candle.close <= signal.tp2_price
                if beyond:
                    realized += self._piece_pnl(side, entry, signal.tp2_price, remaining)
                    fees += signal.tp2_price * remaining * fee_rate
                    exit_price = signal.tp2_price
                    exit_time = candle.timestamp
                    exit_reason = "take_profit_2"
                    remaining = 0.0
                    break

        if remaining > 0:
            last = candles[-1]
            exit_price = last.close
            realized += self._piece_pnl(side, entry, exit_price, remaining)
            fees += exit_price * remaining * fee_rate
            exit_time = last.timestamp
            exit_reason = "end_of_data"

        risk_amount = equity * (cfg.risk_pct / 100.0)
        pnl = realized - fees + funding_total
        return Trade(
            symbol=signal.symbol,
            side=side,
            entry_time=candles[signal.entry_index].timestamp,
            exit_time=exit_time,
            entry_price=round(entry, 8),
            exit_price=round(exit_price, 8),
            qty=qty,
            pnl=round(pnl, 2),
            pnl_pct=round(pnl / equity * 100, 3) if equity else 0.0,
            r_multiple=round(pnl / risk_amount, 3) if risk_amount else 0.0,
            exit_reason=exit_reason,
            fees=round(fees, 2),
            funding=round(funding_total, 2),
            mae_r=round(mae_r, 3),
            mfe_r=round(mfe_r, 3),
            partials=partials,
        )

    @staticmethod
    def _piece_pnl(side: Side, entry: float, exit_price: float, qty: float) -> float:
        if side is Side.LONG:
            return (exit_price - entry) * qty
        return (entry - exit_price) * qty
