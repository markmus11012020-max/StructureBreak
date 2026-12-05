from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from structurebreak_api.models import Base, NotificationOutbox
from structurebreak_api.notification_service import deliver_pending


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with factory() as db_session:
        yield db_session
    await engine.dispose()


async def test_stale_signal_is_expired_without_channels(session: AsyncSession) -> None:
    row = NotificationOutbox(
        id="stale-signal",
        tenant_id=None,
        event="signal",
        title="old signal",
        body="expired",
        severity="warning",
        status="pending",
        created_at=datetime.now(UTC) - timedelta(hours=1),
    )
    session.add(row)
    await session.commit()

    sent = await deliver_pending(session)
    assert sent == 0
    await session.refresh(row)
    assert row.status == "expired"
    assert row.last_error == "stale"


async def test_fresh_trade_stays_pending_without_channels(session: AsyncSession) -> None:
    row = NotificationOutbox(
        id="fresh-trade",
        tenant_id=None,
        event="trade",
        title="new trade",
        body="waiting for channels",
        severity="info",
        status="pending",
        created_at=datetime.now(UTC),
    )
    session.add(row)
    await session.commit()

    sent = await deliver_pending(session)
    assert sent == 0
    await session.refresh(row)
    assert row.status == "pending"
