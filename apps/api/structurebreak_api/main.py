from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import update

from .approval_routes import router as approval_router
from .auth_routes import router as auth_router
from .binance_routes import router as binance_router
from .config import get_settings
from .data_routes import router as data_router
from .db import get_session_factory, init_db
from .engine_routes import router as engine_router
from .execution_routes import router as execution_router
from .market_routes import router as market_router
from .models import DataJob
from .paper_routes import router as paper_router
from .routes import router
from .schemas import HealthOut

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
settings = get_settings()

_db_ready = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _db_ready
    _db_ready = await init_db()
    if not _db_ready:
        logger.warning("running without PostgreSQL; demo endpoints remain available")
    else:
        try:
            async with get_session_factory()() as session:
                result = await session.execute(
                    update(DataJob)
                    .where(DataJob.status.in_(["queued", "running"]))
                    .values(
                        status="failed",
                        error="API restarted during download; start the job again",
                    )
                )
                await session.commit()
                if getattr(result, "rowcount", 0):
                    logger.warning("marked %s interrupted data jobs as failed", result.rowcount)
        except Exception:  # noqa: BLE001 - startup must not fail on job cleanup
            logger.exception("data job cleanup failed")
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="BOS/CHoCH trading system for Binance USDM futures",
    lifespan=lifespan,
    docs_url=None if settings.app_env == "production" else "/docs",
    redoc_url=None,
    openapi_url=None if settings.app_env == "production" else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(data_router)
app.include_router(approval_router)
app.include_router(auth_router)
app.include_router(binance_router)
app.include_router(market_router)
app.include_router(engine_router)
app.include_router(execution_router)
app.include_router(paper_router)


@app.get("/health", response_model=HealthOut)
async def health() -> HealthOut:
    return HealthOut(
        status="ok",
        app=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database=_db_ready,
        llm_configured=settings.llm_configured,
        notifications_configured=bool(
            (
                settings.telegram_bot_token
                and "CHANGE_ME" not in settings.telegram_bot_token
                and settings.telegram_admin_id
            )
            or (
                settings.vk_group_token
                and "CHANGE_ME" not in settings.vk_group_token
                and settings.vk_admin_id
            )
        ),
    )


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/health",
    }
