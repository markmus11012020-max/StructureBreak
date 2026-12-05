from __future__ import annotations

from typing import Any

from .base import Notification


def format_status(health: dict[str, Any], risk: dict[str, Any]) -> str:
    return (
        "StructureBreak\n"
        f"status: {health.get('status', '?')} · env: {health.get('environment', '?')}\n"
        f"DB: {'ok' if health.get('database') else 'fallback'}\n"
        f"LLM: {'configured' if health.get('llm_configured') else 'off'}\n"
        f"equity: {risk.get('equity', '?')}\n"
        f"daily PnL: {risk.get('daily_pnl_pct', 0):+.2f}%\n"
        f"heat: {risk.get('portfolio_heat_pct', 0):.2f}% / {risk.get('max_portfolio_heat_pct', '?')}%\n"
        f"leverage: {risk.get('leverage_default', '?')}x"
    )


def format_positions(positions: list[dict[str, Any]]) -> str:
    if not positions:
        return "Открытых позиций нет."
    lines = ["Позиции:"]
    for position in positions:
        pnl = float(position.get("unrealized_pnl", 0))
        lines.append(
            f"{position.get('symbol')} {str(position.get('side')).upper()} "
            f"{position.get('qty')} @ {position.get('entry_price')} "
            f"· PnL {pnl:+.2f} ({position.get('unrealized_pnl_pct', 0):+.2f}%) "
            f"· liq {position.get('liquidation_price')}"
        )
    return "\n".join(lines)


def format_approvals(approvals: list[dict[str, Any]]) -> str:
    if not approvals:
        return "Нет ожидающих HITL-решений."
    lines = ["Ожидают решения:"]
    for item in approvals:
        if item.get("symbol"):
            confidence = float(item.get("confidence", 0))
            reasons = "; ".join(item.get("reasons") or [])
            live = (item.get("payload") or {}).get("mode") == "live"
            lines.append(
                f"{'LIVE ' if live else ''}{str(item.get('id', ''))[:8]} · "
                f"{item.get('symbol')} {str(item.get('side')).upper()} · "
                f"{confidence:.0%} · {reasons}"
            )
        else:
            lines.append(
                f"{str(item.get('id', ''))[:8]} · {item.get('action')} · {item.get('reason', '')}"
            )
    return "\n".join(lines)


def format_trade_notification(notification: Notification) -> str:
    return (
        f"{notification.title}\n{notification.body}\n"
        f"[{notification.severity.upper()}]"
    )
