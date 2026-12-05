from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from structurebreak_data.binance_vision import download_month

from .db import get_session_factory
from .models import DataJob

logger = logging.getLogger(__name__)
_running: set[asyncio.Task] = set()


def _month_pairs(start: str, end: str) -> list[tuple[int, int]]:
    start_year, start_month = (int(part) for part in start.split("-"))
    end_year, end_month = (int(part) for part in end.split("-"))
    if (end_year, end_month) < (start_year, start_month):
        raise ValueError("end must be >= start")
    pairs: list[tuple[int, int]] = []
    year, month = start_year, start_month
    while (year, month) <= (end_year, end_month):
        pairs.append((year, month))
        month += 1
        if month == 13:
            year += 1
            month = 1
    return pairs


async def _run_download(
    job_id: str,
    *,
    symbol: str,
    timeframe: str,
    start: str,
    end: str,
    data_dir: Path,
) -> None:
    factory = get_session_factory()
    async with factory() as session:
        job = await session.get(DataJob, job_id)
        if job is None:
            return
        months = _month_pairs(start, end)
        total = max(len(months), 1)
        job.status = "running"
        job.progress = 0
        await session.commit()

        for index, (year, month) in enumerate(months, start=1):
            try:
                await asyncio.to_thread(
                    download_month,
                    symbol,
                    timeframe,
                    year,
                    month,
                    data_dir,
                )
            except FileNotFoundError:
                logger.info("no Binance Vision file for %s %s %s-%02d", symbol, timeframe, year, month)
            except Exception as exc:  # noqa: BLE001 - surface the failure in DataJob
                job.status = "failed"
                job.error = f"{type(exc).__name__}: {exc}"[:500]
                job.progress = round((index - 1) / total * 100, 2)
                await session.commit()
                logger.exception("data download failed for %s %s", symbol, timeframe)
                return
            job.progress = round(index / total * 100, 2)
            await session.commit()

        job.status = "completed"
        job.progress = 100.0
        job.error = None
        await session.commit()


def start_download(
    job_id: str,
    *,
    symbol: str,
    timeframe: str,
    start: str,
    end: str,
    data_dir: Path,
) -> None:
    task = asyncio.create_task(
        _run_download(
            job_id,
            symbol=symbol,
            timeframe=timeframe,
            start=start,
            end=end,
            data_dir=data_dir,
        )
    )
    _running.add(task)
    task.add_done_callback(_running.discard)
