from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from structurebreak_notifier import (
    Notification,
    NotificationService,
    TelegramNotifier,
    VKNotifier,
)

from .config import get_settings
from .models import NotificationOutbox, utcnow

logger = logging.getLogger(__name__)


def _build_channels() -> list[Any]:
    settings = get_settings()
    channels: list[Any] = []
    if (
        settings.telegram_bot_token
        and "CHANGE_ME" not in settings.telegram_bot_token
        and settings.telegram_admin_id
    ):
        channels.append(
            TelegramNotifier(settings.telegram_bot_token, settings.telegram_admin_id)
        )
    if (
        settings.vk_group_token
        and "CHANGE_ME" not in settings.vk_group_token
        and settings.vk_admin_id
    ):
        channels.append(VKNotifier(settings.vk_group_token, settings.vk_admin_id))
    return channels


async def deliver_pending(session: AsyncSession, limit: int = 20) -> int:
    now = utcnow()
    stale_result = await session.execute(
        select(NotificationOutbox).where(NotificationOutbox.status == "pending")
    )
    stale = 0
    for row in stale_result.scalars():
        age = now - row.created_at
        max_age = timedelta(minutes=30) if row.event == "signal" else timedelta(hours=6)
        if age > max_age:
            row.status = "expired"
            row.last_error = "stale"
            stale += 1
    if stale:
        await session.commit()
        logger.info("marked %s stale notifications as expired", stale)

    channels = _build_channels()
    if not channels:
        return 0
    result = await session.execute(
        select(NotificationOutbox)
        .where(NotificationOutbox.status == "pending")
        .order_by(NotificationOutbox.created_at)
        .limit(limit)
    )
    rows = list(result.scalars())
    if not rows:
        return 0

    service = NotificationService(channels)
    sent = 0
    for row in rows:
        errors = await service.send(
            Notification(
                id=row.id,
                event=row.event,
                title=row.title,
                body=row.body,
                severity=row.severity,
                symbol=row.symbol,
            )
        )
        row.attempts += 1
        if len(errors) >= len(channels):
            row.status = "failed"
            row.last_error = "; ".join(str(error) for error in errors)[:1000]
            logger.warning("notification %s failed: %s", row.id, row.last_error)
        else:
            row.status = "sent"
            row.sent_at = utcnow()
            if errors:
                row.last_error = "; ".join(str(error) for error in errors)[:1000]
            sent += 1
    await session.commit()

    for channel in channels:
        close = getattr(channel, "close", None)
        if close is not None:
            try:
                await close()
            except Exception:  # noqa: BLE001
                logger.debug("failed to close notification channel", exc_info=True)
    return sent
