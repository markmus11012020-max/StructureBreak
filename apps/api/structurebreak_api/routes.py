from __future__ import annotations

import time
import uuid

from fastapi import APIRouter
from openai import AsyncOpenAI
from structurebreak_core import StrategyConfig

from .config import get_settings
from .demo import demo_candles, demo_facts, demo_position, demo_zones, symbol_list
from .schemas import (
    AIChatRequest,
    AIChatResponse,
    BacktestRequest,
    BacktestResponse,
    CandleOut,
    KillSwitchRequest,
    KillSwitchResponse,
    PositionOut,
    RiskOut,
    SymbolOut,
    ZoneOut,
)

router = APIRouter(prefix="/api/v1")
settings = get_settings()

SYSTEM_PROMPT = """Ты — ИИ-ассистент торговой системы StructureBreak.
Правила:
1. Ты не считаешь индикаторы, уровни, PnL или ликвидацию. Эти факты приходят от детерминированного ядра.
2. Ты интерпретируешь факты: структуру BOS/CHoCH, зоны проторговки, профиль объёма, конфликт старшего и младшего таймфреймов.
3. Ты не даёшь гарантий доходности и не заменяешь риск-менеджмент.
4. Если данных не хватает, скажи об этом.
5. Отвечай кратко, по-русски, с указанием источников/фактов.
6. Ты можешь рекомендовать подтвердить, отклонить, приостановить торговлю, но не исполняешь действия.
"""


@router.get("/symbols", response_model=list[SymbolOut])
async def symbols() -> list[SymbolOut]:
    return [SymbolOut(**item) for item in symbol_list()]


@router.get("/config/defaults", response_model=StrategyConfig)
async def default_config() -> StrategyConfig:
    return StrategyConfig()


@router.get("/demo/candles", response_model=list[CandleOut])
async def candles(symbol: str = "BTCUSDT", limit: int = 420) -> list[CandleOut]:
    return [CandleOut.from_candle(candle) for candle in demo_candles(symbol, limit=limit)]


@router.get("/demo/zones", response_model=list[ZoneOut])
async def zones(symbol: str = "BTCUSDT", timeframe: str = "1h") -> list[ZoneOut]:
    return demo_zones(symbol, timeframe=timeframe)


@router.get("/positions", response_model=list[PositionOut])
async def positions(symbol: str = "BTCUSDT") -> list[PositionOut]:
    if settings.demo_mode:
        return [demo_position(symbol)]
    return []


@router.get("/risk", response_model=RiskOut)
async def risk() -> RiskOut:
    return RiskOut(
        equity=10_000.0,
        risk_per_trade_pct=settings.risk_default_pct,
        max_risk_per_trade_pct=settings.risk_max_pct,
        leverage_default=settings.leverage_default,
        leverage_max=settings.leverage_max,
        max_portfolio_heat_pct=settings.max_portfolio_heat_pct,
        max_daily_loss_pct=settings.max_daily_loss_pct,
        max_drawdown_pct=settings.max_drawdown_pct,
        max_positions=settings.max_positions,
        portfolio_heat_pct=2.0,
        daily_pnl_pct=0.0,
        drawdown_pct=0.0,
    )


@router.post("/ai/chat", response_model=AIChatResponse)
async def ai_chat(request: AIChatRequest) -> AIChatResponse:
    started = time.perf_counter()
    facts = demo_facts(request.symbol)
    facts_text = (
        f"Факты ядра по {facts['symbol']}: цена {facts['mark_price']}, "
        f"зон {facts['zones']}, POC {facts['poc']}, VAH {facts['vah']}, VAL {facts['val']}."
    )
    if not settings.llm_configured:
        content = (
            "AI-провайдер пока не настроен: заполните LLM_PRIMARY_API_KEY в .env. "
            "Детерминированное ядро при этом работает. "
            f"{facts_text} "
            "После подключения ключа здесь появится интерпретация структуры, "
            "профиля объёма и конфликтов таймфреймов."
        )
        return AIChatResponse(
            content=content,
            provider_configured=False,
            model=settings.llm_primary_model,
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    client = AsyncOpenAI(
        base_url=settings.llm_primary_base_url,
        api_key=settings.llm_primary_api_key,
        timeout=settings.llm_primary_timeout_seconds,
    )
    try:
        response = await client.chat.completions.create(
            model=settings.llm_primary_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"{facts_text}\n\nВопрос пользователя: {request.message}",
                },
            ],
            max_tokens=settings.llm_primary_max_tokens,
            temperature=0.2,
        )
        content = response.choices[0].message.content or ""
    except Exception as exc:  # noqa: BLE001 - surface a safe fallback
        content = f"AI временно недоступен ({type(exc).__name__}). {facts_text}"
    finally:
        await client.close()

    return AIChatResponse(
        content=content,
        provider_configured=True,
        model=settings.llm_primary_model,
        latency_ms=int((time.perf_counter() - started) * 1000),
    )


@router.post("/kill-switch", response_model=KillSwitchResponse)
async def kill_switch(request: KillSwitchRequest) -> KillSwitchResponse:
    if request.scope == "flatten_all" and not request.confirm:
        return KillSwitchResponse(
            status="confirmation_required",
            scope=request.scope,
            message="flatten_all requires confirm=true and 2FA in production",
        )
    return KillSwitchResponse(
        status="accepted",
        scope=request.scope,
        message="Demo mode: kill switch accepted; no exchange order was sent.",
    )


@router.post("/backtests", response_model=BacktestResponse)
async def create_backtest(request: BacktestRequest) -> BacktestResponse:
    run_id = str(uuid.uuid4())
    return BacktestResponse(
        id=run_id,
        status="queued",
        message=(
            f"Backtest {request.symbol} {request.timeframe} queued. "
            "The worker will be connected in the next increment."
        ),
    )


@router.get("/facts/{symbol}")
async def facts(symbol: str) -> dict:
    return demo_facts(symbol)
