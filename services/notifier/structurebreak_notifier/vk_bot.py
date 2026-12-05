from __future__ import annotations

import asyncio
import os
from typing import Any

import httpx

from .api_client import BotAPIClient
from .formatting import format_approvals, format_positions, format_status

VK_API = "https://api.vk.com/method"
TOKEN = os.getenv("VK_GROUP_TOKEN", "")
API_TOKEN = os.getenv("BOT_API_TOKEN", "")
API_URL = os.getenv("BOT_API_BASE_URL", "http://localhost:8000")
ALLOWED = {
    int(item)
    for item in os.getenv("VK_ALLOWED_IDS", os.getenv("VK_ADMIN_ID", "0")).split(",")
    if item.strip().isdigit() and int(item) > 0
}
api = BotAPIClient(API_URL, token=API_TOKEN)


class VKLongPoll:
    def __init__(self, token: str, api_version: str = "5.199") -> None:
        self.token = token
        self.api_version = api_version
        self.client = httpx.AsyncClient(timeout=40.0)

    async def call(self, method: str, **params: Any) -> Any:
        payload = {"access_token": self.token, "v": self.api_version, **params}
        response = await self.client.post(f"{VK_API}/{method}", data=payload)
        response.raise_for_status()
        body = response.json()
        if "error" in body:
            raise RuntimeError(body["error"])
        return body["response"]

    async def server(self) -> dict[str, Any]:
        return await self.call("groups.getLongPollServer", group_id=os.getenv("VK_GROUP_ID", ""))

    async def send(self, peer_id: int, message: str) -> None:
        await self.call("messages.send", peer_id=peer_id, message=message, random_id=0)

    async def run(self) -> None:
        server = await self.server()
        key, server_url, ts = server["key"], server["server"], server["ts"]
        while True:
            response = await self.client.get(
                server_url,
                params={"act": "a_check", "key": key, "ts": ts, "wait": 25},
            )
            response.raise_for_status()
            body = response.json()
            if "failed" in body:
                server = await self.server()
                key, server_url, ts = server["key"], server["server"], server["ts"]
                continue
            ts = body.get("ts", ts)
            for update in body.get("updates", []):
                if update.get("type") == "message_new":
                    await handle_message(update["object"]["message"])


def allowed(user_id: int) -> bool:
    return bool(ALLOWED and user_id in ALLOWED)


async def handle_message(message: dict[str, Any]) -> None:
    peer_id = int(message.get("peer_id") or message.get("from_id") or 0)
    user_id = int(message.get("from_id") or 0)
    text = (message.get("text") or "").strip()
    if text == "/id":
        await VK_LONG_POLL.send(
            peer_id,
            f"Ваш VK ID: {user_id}\nДобавьте его в VK_ADMIN_ID на сервере.",
        )
        return
    if not allowed(user_id):
        await VK_LONG_POLL.send(peer_id, "Доступ запрещён.")
        return

    if text in {"/start", "начать"}:
        await VK_LONG_POLL.send(
            peer_id,
            "StructureBreak бот на связи.\n"
            "/status /positions /pnl /approvals /stop /approve <id> /reject <id>",
        )
    elif text == "/status":
        health, risk = await asyncio.gather(api.health(), api.risk())
        await VK_LONG_POLL.send(peer_id, format_status(health, risk))
    elif text == "/positions":
        await VK_LONG_POLL.send(peer_id, format_positions(await api.positions()))
    elif text == "/pnl":
        risk = await api.risk()
        await VK_LONG_POLL.send(
            peer_id,
            f"Daily PnL: {risk.get('daily_pnl_pct', 0):+.2f}%\n"
            f"Drawdown: {risk.get('drawdown_pct', 0):.2f}%",
        )
    elif text == "/approvals":
        await VK_LONG_POLL.send(peer_id, format_approvals(await api.approvals()))
    elif text == "/stop":
        result = await api.kill_switch("pause_new_entries")
        await VK_LONG_POLL.send(peer_id, f"Kill switch: {result.get('status')}")
    elif text.startswith("/approve "):
        await api.approve(text.split(maxsplit=1)[1], actor=f"vk:{user_id}")
        await VK_LONG_POLL.send(peer_id, "HITL подтверждён.")
    elif text.startswith("/reject "):
        await api.reject(text.split(maxsplit=1)[1], actor=f"vk:{user_id}")
        await VK_LONG_POLL.send(peer_id, "HITL отклонён.")
    else:
        response = await api.chat(text, symbol="BTCUSDT")
        await VK_LONG_POLL.send(peer_id, response.get("content", "Нет ответа"))


VK_LONG_POLL = VKLongPoll(TOKEN)


async def main() -> None:
    if not TOKEN:
        raise SystemExit("VK_GROUP_TOKEN is empty")
    if not API_TOKEN:
        raise SystemExit("BOT_API_TOKEN is empty")
    await VK_LONG_POLL.run()


if __name__ == "__main__":
    asyncio.run(main())
