from __future__ import annotations

from typing import Any

import httpx


class BotAPIClient:
    def __init__(
        self, base_url: str, *, token: str = "", timeout: float = 20.0
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.headers = {"X-Bot-Token": token} if token else {}

    async def _get(self, path: str) -> Any:
        async with httpx.AsyncClient(
            base_url=self.base_url, timeout=self.timeout, headers=self.headers
        ) as client:
            response = await client.get(path)
            response.raise_for_status()
            return response.json()

    async def _post(self, path: str, payload: dict[str, Any] | None = None) -> Any:
        async with httpx.AsyncClient(
            base_url=self.base_url, timeout=self.timeout, headers=self.headers
        ) as client:
            response = await client.post(path, json=payload or {})
            response.raise_for_status()
            return response.json()

    async def health(self) -> dict[str, Any]:
        return await self._get("/health")

    async def positions(self) -> list[dict[str, Any]]:
        return await self._get("/api/v1/positions")

    async def risk(self) -> dict[str, Any]:
        return await self._get("/api/v1/risk")

    async def approvals(self) -> list[dict[str, Any]]:
        return await self._get("/api/v1/paper/approvals")

    async def approve(self, approval_id: str, actor: str = "telegram") -> dict[str, Any]:
        return await self._post(
            f"/api/v1/paper/approvals/{approval_id}/approve", {"actor": actor}
        )

    async def reject(self, approval_id: str, actor: str = "telegram") -> dict[str, Any]:
        return await self._post(
            f"/api/v1/paper/approvals/{approval_id}/reject", {"actor": actor}
        )

    async def kill_switch(self, scope: str = "pause_new_entries") -> dict[str, Any]:
        return await self._post(
            "/api/v1/kill-switch", {"scope": scope, "confirm": scope == "flatten_all"}
        )

    async def chat(self, message: str, symbol: str = "BTCUSDT") -> dict[str, Any]:
        return await self._post(
            "/api/v1/ai/chat", {"message": message, "symbol": symbol, "context": {}}
        )
