from __future__ import annotations

import asyncio
import logging
import os

from sqlalchemy import select

from .db import get_session_factory, init_db
from .execution_service import live_cycle
from .models import PaperAccount
from .notification_service import deliver_pending
from .paper_service import run_cycle

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("structurebreak.paper_worker")


async def run_once() -> int:
    factory = get_session_factory()
    processed = 0
    async with factory() as session:
        result = await session.execute(select(PaperAccount))
        accounts = list(result.scalars())
    for account in accounts:
        async with factory() as session:
            current = await session.get(PaperAccount, account.id)
            if current is None:
                continue
            try:
                await run_cycle(session, current)
                await live_cycle(session, current)
                await session.commit()
                processed += 1
            except Exception as exc:  # noqa: BLE001 - a cycle must never kill the worker
                await session.rollback()
                logger.exception("paper cycle failed for account %s", account.id)
                async with factory() as error_session:
                    failed = await error_session.get(PaperAccount, account.id)
                    if failed is not None:
                        failed.last_error = f"{type(exc).__name__}: {exc}"[:500]
                        await error_session.commit()
    try:
        async with factory() as session:
            sent = await deliver_pending(session)
            if sent:
                logger.info("delivered %s notifications", sent)
    except Exception:  # noqa: BLE001 - notifications must not kill the worker
        logger.exception("notification delivery failed")
    return processed


async def main() -> None:
    await init_db()
    interval = max(int(os.getenv("PAPER_INTERVAL_SECONDS", "60")), 10)
    logger.info("paper worker started; interval=%ss", interval)
    while True:
        try:
            count = await run_once()
            if count:
                logger.debug("processed %s paper accounts", count)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            logger.exception("paper worker loop error")
        await asyncio.sleep(interval)


if __name__ == "__main__":
    asyncio.run(main())
