from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class Notification:
    event: str
    title: str
    body: str
    severity: str = "info"
    symbol: str | None = None
    action_url: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    id: str | None = None


class Notifier(Protocol):
    async def send(self, notification: Notification) -> None: ...
