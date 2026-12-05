from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .db import init_db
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
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="BOS/CHoCH trading system for Binance USDM futures",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/health", response_model=HealthOut)
async def health() -> HealthOut:
    return HealthOut(
        status="ok",
        app=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database=_db_ready,
        llm_configured=settings.llm_configured,
    )


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/health",
    }
