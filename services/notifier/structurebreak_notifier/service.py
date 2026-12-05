from __future__ import annotations

import asyncio
import logging
from collections.abc import Iterable

from .base import Notification, Notifier

logger = logging.getLogger(__name__)


class NotificationService:
    """Fan-out notifications to every configured channel.

    The customer requires trade actions to reach VK and Telegram simultaneously.
    A failure in one channel must not block the other.
    """

    def __init__(self, notifiers: Iterable[Notifier]) -> None:
        self.notifiers = list(notifiers)
        self._sent: set[str] = set()

    async def send(self, notification: Notification) -> list[BaseException]:
        key = notification.id or f"{notification.event}:{notification.title}:{notification.body}"
        if key in self._sent:
            return []
        self._sent.add(key)
        results = await asyncio.gather(
            *(notifier.send(notification) for notifier in self.notifiers),
            return_exceptions=True,
        )
        errors: list[BaseException] = []
        for result in results:
            if isinstance(result, BaseException):
                errors.append(result)
                logger.warning("notification channel failed: %s", result)
        if len(errors) == len(self.notifiers):
            # Do not keep a failed notification in the dedup set forever.
            self._sent.discard(key)
        return errors

    def trade_action(
        self,
        event: str,
        symbol: str,
        side: str,
        price: float,
        pnl_pct: float | None = None,
        reason: str = "",
    ) -> Notification:
        title = {
            "entry": "Вход в позицию",
            "exit": "Выход из позиции",
            "take_profit": "Take-profit",
            "stop_loss": "Stop-loss",
            "partial": "Частичная фиксация",
            "cancel": "Ордер отменён",
        }.get(event, event)
        body = f"{symbol} · {side.upper()} · цена {price}"
        if pnl_pct is not None:
            body += f" · PnL {pnl_pct:+.2f}%"
        if reason:
            body += f"\n{reason}"
        return Notification(
            event=event,
            title=title,
            body=body,
            severity="warning" if event in {"stop_loss", "cancel"} else "info",
            symbol=symbol,
        )
