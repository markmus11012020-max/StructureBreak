from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from .auth import get_current_user
from .config import get_settings
from .data_service import coverage, load_candles, real_zones
from .schemas import CandleOut, DataCoverageOut, ZoneOut

router = APIRouter(prefix="/api/v1/data", dependencies=[Depends(get_current_user)])
settings = get_settings()


@router.get("/coverage", response_model=list[DataCoverageOut])
async def data_coverage() -> list[DataCoverageOut]:
    return coverage(settings.data_dir)


@router.get("/candles", response_model=list[CandleOut])
async def data_candles(
    symbol: str = "BTCUSDT",
    timeframe: str = "1h",
    start: str | None = None,
    end: str | None = None,
    limit: int = 500,
) -> list[CandleOut]:
    candles = load_candles(
        settings.data_dir,
        symbol,
        timeframe,
        start=start,
        end=end,
        limit=limit,
    )
    if not candles:
        raise HTTPException(
            status_code=404,
            detail=(
                f"no local data for {symbol} {timeframe}; "
                "download it with `python -m structurebreak_data.cli download`"
            ),
        )
    return [CandleOut.from_candle(candle) for candle in candles]


@router.get("/zones", response_model=list[ZoneOut])
async def data_zones(
    symbol: str = "BTCUSDT",
    timeframe: str = "1h",
    start: str | None = None,
    end: str | None = None,
    limit_zones: int = 8,
) -> list[ZoneOut]:
    zones = real_zones(
        settings.data_dir,
        symbol,
        timeframe,
        start=start,
        end=end,
        limit_zones=limit_zones,
    )
    if not zones:
        raise HTTPException(
            status_code=404,
            detail=f"no zones for {symbol} {timeframe}; check local data coverage",
        )
    return zones
