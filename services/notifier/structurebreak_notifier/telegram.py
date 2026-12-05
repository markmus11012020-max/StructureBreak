from __future__ import annotations

from aiogram import Bot
from aiogram.enums import ParseMode

from .base import Notification


class TelegramNotifier:
    def __init__(self, token: str, chat_id: int) -> None:
        self.bot = Bot(token=token)
        self.chat_id = chat_id

    async def send(self, notification: Notification) -> None:
        text = (
            f"<b>{notification.title}</b>\n"
            f"{notification.body}\n"
            f"<i>{notification.severity.upper()}"
            f"{' · ' + notification.symbol if notification.symbol else ''}</i>"
        )
        await self.bot.send_message(self.chat_id, text, parse_mode=ParseMode.HTML)

    async def close(self) -> None:
        await self.bot.session.close()
