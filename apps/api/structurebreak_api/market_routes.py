from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException
from structurebreak_core import (
    Candle,
    StrategyConfig,
    TimeframeState,
    Zone,
    analyze_structure,
    compute_volume_profile,
    detect_conflict,
    detect_consolidation_zones,
    zone_volume_profile,
)

from .auth import get_current_user
from .config import get_settings
from .schemas import (
    CandleOut,
    MarketConflictOut,
    MarketContextOut,
    MarketStateOut,
    TickerOut,
    ZoneOut,
)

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


async def fetch_klines(symbol: str, interval: str, limit: int) -> list[Candle]:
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
    candles = await fetch_klines(symbol, interval, limit)
    return [CandleOut.from_candle(candle) for candle in candles]


@router.get("/context", response_model=MarketContextOut)
async def context(symbol: str = "BTCUSDT") -> MarketContextOut:
    timeframes = ["1w", "1d", "4h", "1h", "15m", "5m"]
    candles_by_tf = await asyncio.gather(
        *[fetch_klines(symbol, timeframe, 200) for timeframe in timeframes]
    )
    config = StrategyConfig()
    states: dict[str, TimeframeState] = {}
    outputs: list[MarketStateOut] = []
    for timeframe, candles in zip(timeframes, candles_by_tf, strict=True):
        structure = analyze_structure(candles, config)
        last_event = structure.last_choch or structure.last_bos
        state = TimeframeState(
            timeframe=timeframe,
            trend=structure.trend,
            last_event=last_event.type if last_event else None,
            confidence=0.7 if last_event else 0.3,
        )
        states[timeframe] = state
        outputs.append(
            MarketStateOut(
                timeframe=timeframe,
                trend=state.trend.value,
                last_event=state.last_event.value if state.last_event else None,
                confidence=state.confidence,
            )
        )

    conflict = detect_conflict(states)
    conflict_out = None
    if conflict is not None:
        conflict_out = MarketConflictOut(
            conflict_type=conflict.conflict_type,
            severity=conflict.severity,
            htf_timeframe=conflict.htf_state.timeframe,
            htf_trend=conflict.htf_state.trend.value,
            ltf_timeframe=conflict.ltf_state.timeframe,
            ltf_trend=conflict.ltf_state.trend.value,
        )
    return MarketContextOut(
        symbol=symbol,
        states=outputs,
        conflict=conflict_out,
        updated_at=datetime.now(UTC),
    )


@router.get("/zones", response_model=list[ZoneOut])
async def zones(
    symbol: str = "BTCUSDT",
    interval: str = "1h",
    limit: int = 500,
) -> list[ZoneOut]:
    candles = await fetch_klines(symbol, interval, limit)
    if not candles:
        return []
    config = StrategyConfig()
    detected = detect_consolidation_zones(
        candles,
        min_zone_bars=config.volume_profile.min_zone_bars,
        max_zone_range_atr=config.volume_profile.max_zone_range_atr,
    )
    recent = [zone for zone in detected if zone.end_index >= len(candles) - 240]
    result: list[ZoneOut] = []
    for zone in recent[-8:]:
        profile = zone_volume_profile(
            candles,
            zone,
            bins=config.volume_profile.bins,
            value_area=config.volume_profile.value_area,
            close_weight=config.volume_profile.close_weight,
        )
        result.append(ZoneOut.from_zone(zone, profile))

    # Always expose a market-wide profile so POC/VAH/VAL are visible even when
    # the market is trending and no tight consolidation exists.
    segment = candles[-min(240, len(candles)) :]
    if segment:
        market_zone = Zone(
            kind="market",
            start_index=len(candles) - len(segment),
            end_index=len(candles) - 1,
            start_time=segment[0].timestamp,
            end_time=segment[-1].timestamp,
            low=min(candle.low for candle in segment),
            high=max(candle.high for candle in segment),
            touches=0,
            volume=float(sum(candle.volume for candle in segment)),
        )
        profile = compute_volume_profile(
            segment,
            bins=config.volume_profile.bins,
            value_area=config.volume_profile.value_area,
            close_weight=config.volume_profile.close_weight,
        )
        result.append(ZoneOut.from_zone(market_zone, profile))
    return result
