from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any
from urllib.parse import urlencode

import httpx

PROD_URL = "https://fapi.binance.com"
TESTNET_URL = "https://testnet.binancefuture.com"


class BinanceAPIError(RuntimeError):
    def __init__(self, status_code: int, code: int | None, message: str) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(f"Binance API error {code}: {message} (HTTP {status_code})")


class BinanceFuturesClient:
    """Minimal, auditable USDM Futures REST client.

    Withdrawal endpoints are intentionally absent. The client is used by the
    execution service, which runs with a trade-only API key.
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        *,
        testnet: bool = True,
        base_url: str | None = None,
        timeout: float = 10.0,
        recv_window: int = 5000,
    ) -> None:
        self.api_key = api_key
        self.api_secret = api_secret.encode()
        self.base_url = base_url or (TESTNET_URL if testnet else PROD_URL)
        self.recv_window = recv_window
        self._client = httpx.AsyncClient(base_url=self.base_url, timeout=timeout)

    async def close(self) -> None:
        await self._client.aclose()

    def _signed_params(self, params: dict[str, Any]) -> dict[str, Any]:
        payload = {k: v for k, v in params.items() if v is not None}
        payload["timestamp"] = int(time.time() * 1000)
        payload["recvWindow"] = self.recv_window
        query = urlencode(payload)
        signature = hmac.new(self.api_secret, query.encode(), hashlib.sha256).hexdigest()
        payload["signature"] = signature
        return payload

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        signed: bool = False,
    ) -> Any:
        payload = dict(params or {})
        if signed:
            payload = self._signed_params(payload)
        headers = {"X-MBX-APIKEY": self.api_key} if signed else {}
        response = await self._client.request(method, path, params=payload, headers=headers)
        if response.status_code >= 400:
            try:
                body = response.json()
            except Exception:  # noqa: BLE001
                body = {}
            raise BinanceAPIError(response.status_code, body.get("code"), body.get("msg", response.text))
        return response.json()

    async def ping(self) -> dict:
        return await self._request("GET", "/fapi/v1/ping")

    async def server_time(self) -> dict:
        return await self._request("GET", "/fapi/v1/time")

    async def exchange_info(self) -> dict:
        return await self._request("GET", "/fapi/v1/exchangeInfo")

    async def account(self) -> dict:
        return await self._request("GET", "/fapi/v2/account", signed=True)

    async def position_risk(self, symbol: str | None = None) -> list[dict]:
        params = {"symbol": symbol} if symbol else {}
        return await self._request("GET", "/fapi/v2/positionRisk", params=params, signed=True)

    async def open_orders(self, symbol: str | None = None) -> list[dict]:
        params = {"symbol": symbol} if symbol else {}
        return await self._request("GET", "/fapi/v1/openOrders", params=params, signed=True)

    async def set_leverage(self, symbol: str, leverage: int) -> dict:
        return await self._request(
            "POST",
            "/fapi/v1/leverage",
            params={"symbol": symbol, "leverage": leverage},
            signed=True,
        )

    async def set_margin_mode(self, symbol: str, margin_mode: str = "ISOLATED") -> dict:
        return await self._request(
            "POST",
            "/fapi/v1/marginType",
            params={"symbol": symbol, "marginType": margin_mode},
            signed=True,
        )

    async def new_order(self, **params: Any) -> dict:
        return await self._request("POST", "/fapi/v1/order", params=params, signed=True)

    async def cancel_order(self, symbol: str, order_id: int | None = None, client_order_id: str | None = None) -> dict:
        params: dict[str, Any] = {"symbol": symbol}
        if order_id is not None:
            params["orderId"] = order_id
        if client_order_id is not None:
            params["origClientOrderId"] = client_order_id
        return await self._request("DELETE", "/fapi/v1/order", params=params, signed=True)

    async def cancel_all_orders(self, symbol: str) -> dict:
        return await self._request(
            "DELETE", "/fapi/v1/allOpenOrders", params={"symbol": symbol}, signed=True
        )

    async def create_listen_key(self) -> dict:
        return await self._request("POST", "/fapi/v1/listenKey", signed=False)
