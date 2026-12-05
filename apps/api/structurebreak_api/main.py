from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .approval_routes import router as approval_router
from .auth_routes import router as auth_router
from .binance_routes import router as binance_router
from .config import get_settings
from .data_routes import router as data_router
from .db import init_db
from .engine_routes import router as engine_router
from .market_routes import router as market_router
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
    )


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/health",
    }
