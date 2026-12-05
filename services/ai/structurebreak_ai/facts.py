from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class FactsPack:
    """Structured facts produced by the deterministic core.

    The AI must not invent or recalculate these values. It may only explain
    them, compare them and recommend a human action.
    """

    symbol: str
    price: float
    trend: str
    last_event: str | None = None
    zones: list[dict[str, Any]] = field(default_factory=list)
    profile: dict[str, float] | None = None
    conflict: dict[str, Any] | None = None
    risk: dict[str, Any] = field(default_factory=dict)
    positions: list[dict[str, Any]] = field(default_factory=list)
    news: list[dict[str, Any]] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    def to_prompt(self) -> str:
        lines = [
            f"Symbol: {self.symbol}",
            f"Price: {self.price}",
            f"Trend: {self.trend}",
            f"Last event: {self.last_event or 'none'}",
            f"Zones: {len(self.zones)}",
        ]
        if self.profile:
            lines.append(
                "Volume profile: "
                f"POC={self.profile.get('poc')}, "
                f"VAH={self.profile.get('vah')}, "
                f"VAL={self.profile.get('val')}"
            )
        if self.conflict:
            lines.append(f"Conflict: {self.conflict}")
        if self.risk:
            lines.append(f"Risk: {self.risk}")
        if self.positions:
            lines.append(f"Positions: {self.positions}")
        if self.news:
            lines.append(f"News: {self.news[:5]}")
        return "\n".join(lines)
