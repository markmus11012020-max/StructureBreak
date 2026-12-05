from __future__ import annotations

import secrets

import httpx

from .base import Notification

VK_API_URL = "https://api.vk.com/method/messages.send"


class VKNotifier:
    def __init__(self, token: str, peer_id: int, api_version: str = "5.199") -> None:
        self.token = token
        self.peer_id = peer_id
        self.api_version = api_version

    async def send(self, notification: Notification) -> None:
        text = (
            f"{notification.title}\n"
            f"{notification.body}\n"
            f"[{notification.severity.upper()}"
            f"{' · ' + notification.symbol if notification.symbol else ''}]"
        )
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                VK_API_URL,
                data={
                    "access_token": self.token,
                    "v": self.api_version,
                    "peer_id": self.peer_id,
                    "message": text,
                    "random_id": secrets.randbelow(2_147_483_647) + 1,
                },
            )
            response.raise_for_status()
