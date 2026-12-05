from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import get_current_user
from .config import get_settings
from .data_jobs import start_download
from .data_service import coverage, load_candles, real_zones
from .db import get_session
from .models import DataJob, User
from .schemas import (
    CandleOut,
    DataCoverageOut,
    DataDownloadRequest,
    DataJobOut,
    ZoneOut,
)

router = APIRouter(prefix="/api/v1/data", dependencies=[Depends(get_current_user)])
settings = get_settings()

ALLOWED_SYMBOLS = {"BTCUSDT", "PAXGUSDT"}
ALLOWED_TIMEFRAMES = {"1m", "5m", "15m", "1h", "4h", "1d"}


def _job_out(job: DataJob) -> DataJobOut:
    return DataJobOut(
        id=job.id,
        symbol=job.symbol,
        timeframe=job.timeframe,
        start=job.start,
        end=job.end,
        status=job.status,
        progress=float(job.progress or 0),
        error=job.error,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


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


@router.post("/download", response_model=DataJobOut)
async def download_data(
    request: DataDownloadRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> DataJobOut:
    symbol = request.symbol.upper()
    if symbol not in ALLOWED_SYMBOLS:
        raise HTTPException(status_code=400, detail="symbol must be BTCUSDT or PAXGUSDT")
    if request.timeframe not in ALLOWED_TIMEFRAMES:
        raise HTTPException(status_code=400, detail="unsupported timeframe")
    start_year, start_month = (int(part) for part in request.start.split("-"))
    end_year, end_month = (int(part) for part in request.end.split("-"))
    if (end_year, end_month) < (start_year, start_month):
        raise HTTPException(status_code=400, detail="end must be >= start")
    try:
        job = DataJob(
            id=str(uuid.uuid4()),
            tenant_id=user.tenant_id,
            symbol=symbol,
            timeframe=request.timeframe,
            start=request.start,
            end=request.end,
            status="queued",
            progress=0,
            error=None,
        )
        session.add(job)
        await session.commit()
        await session.refresh(job)
    except Exception as exc:  # noqa: BLE001 - date range validation
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    start_download(
        job.id,
        symbol=symbol,
        timeframe=request.timeframe,
        start=request.start,
        end=request.end,
        data_dir=settings.data_dir,
    )
    return _job_out(job)


@router.get("/jobs", response_model=list[DataJobOut])
async def data_jobs(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[DataJobOut]:
    jobs = (
        await session.scalars(
            select(DataJob)
            .where(DataJob.tenant_id == user.tenant_id)
            .order_by(DataJob.created_at.desc())
            .limit(20)
        )
    ).all()
    return [_job_out(job) for job in jobs]
