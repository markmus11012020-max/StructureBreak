from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException
from structurebreak_core import (
    Candle,
    StrategyConfig,
    detect_consolidation_zones,
    zone_volume_profile,
)

from .auth import get_current_user
from .config import get_settings
from .schemas import CandleOut, TickerOut, ZoneOut

router = APIRouter(
    prefix="/api/v1/market",
    dependencies=[Depends(get_current_user)],
)
settings = get_settings()
_cache: dict[str, tuple[float, Any]] = {}


async def _binance_get(path: str, params: dict[str, Any], ttl: float = 2.0) -> Any:
    key = f"{path}:{sorted(params.items())}"
    now = time.monotonic()
    cached = _cache.get(key)
    if cached and now - cached[0] < ttl:
        return cached[1]

    try:
        async with httpx.AsyncClient(
            base_url=settings.market_data_base_url,
            timeout=10.0,
        ) as client:
            response = await client.get(path, params=params)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Binance market data unavailable") from exc

    if response.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail=f"Binance market data error: HTTP {response.status_code}",
        )
    data = response.json()
    _cache[key] = (now, data)
    return data


async def _klines(symbol: str, interval: str, limit: int) -> list[Candle]:
    rows = await _binance_get(
        "/fapi/v1/klines",
        {"symbol": symbol.upper(), "interval": interval, "limit": min(limit, 1500)},
        ttl=2.0,
    )
    candles: list[Candle] = []
    for row in rows:
        candles.append(
            Candle(
                timestamp=datetime.fromtimestamp(row[0] / 1000, tz=UTC),
                open=float(row[1]),
                high=float(row[2]),
                low=float(row[3]),
                close=float(row[4]),
                volume=float(row[5]),
            )
        )
    return candles


@router.get("/ticker", response_model=TickerOut)
async def ticker(symbol: str = "BTCUSDT") -> TickerOut:
    data = await _binance_get(
        "/fapi/v1/ticker/24hr",
        {"symbol": symbol.upper()},
        ttl=2.0,
    )
    return TickerOut(
        symbol=data["symbol"],
        last_price=float(data["lastPrice"]),
        change_pct=float(data["priceChangePercent"]),
        high=float(data["highPrice"]),
        low=float(data["lowPrice"]),
        volume=float(data["volume"]),
        quote_volume=float(data["quoteVolume"]),
        timestamp=datetime.now(UTC),
    )


@router.get("/klines", response_model=list[CandleOut])
async def klines(
    symbol: str = "BTCUSDT",
    interval: str = "1h",
    limit: int = 500,
) -> list[CandleOut]:
    candles = await _klines(symbol, interval, limit)
    return [CandleOut.from_candle(candle) for candle in candles]


@router.get("/zones", response_model=list[ZoneOut])
async def zones(
    symbol: str = "BTCUSDT",
    interval: str = "1h",
    limit: int = 500,
) -> list[ZoneOut]:
    candles = await _klines(symbol, interval, limit)
    if not candles:
        return []
    config = StrategyConfig()
    detected = detect_consolidation_zones(
        candles,
        min_zone_bars=config.volume_profile.min_zone_bars,
        max_zone_range_atr=config.volume_profile.max_zone_range_atr,
    )
    result: list[ZoneOut] = []
    for zone in detected[-8:]:
        profile = zone_volume_profile(
            candles,
            zone,
            bins=config.volume_profile.bins,
            value_area=config.volume_profile.value_area,
            close_weight=config.volume_profile.close_weight,
        )
        result.append(ZoneOut.from_zone(zone, profile))
    return result
