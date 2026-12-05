from __future__ import annotations

import time
import uuid

from fastapi import APIRouter, Depends
from openai import AsyncOpenAI
from sqlalchemy.ext.asyncio import AsyncSession
from structurebreak_core import StrategyConfig

from .auth import get_current_user
from .backtest_service import run_local_backtest
from .config import get_settings
from .db import get_session
from .demo import demo_candles, demo_facts, demo_zones, symbol_list
from .engine_routes import evaluate_market
from .execution_service import (
    flatten_live_positions,
    get_execution_settings,
    set_execution_mode,
)
from .models import User
from .paper_service import kill_switch as paper_kill_switch
from .paper_service import paper_state
from .schemas import (
    AIChatRequest,
    AIChatResponse,
    BacktestMetricsOut,
    BacktestRequest,
    BacktestResponse,
    BacktestTradeOut,
    CandleOut,
    KillSwitchRequest,
    KillSwitchResponse,
    PositionOut,
    RiskOut,
    SymbolOut,
    ZoneOut,
)

router = APIRouter(prefix="/api/v1", dependencies=[Depends(get_current_user)])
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
async def positions(
    symbol: str | None = None,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[PositionOut]:
    state = await paper_state(session, user.tenant_id)
    result: list[PositionOut] = []
    for item in state["positions"]:
        if symbol and item["symbol"] != symbol.upper():
            continue
        result.append(
            PositionOut(
                id=item["id"],
                symbol=item["symbol"],
                side=item["side"],
                qty=item["qty"],
                entry_price=item["entry_price"],
                mark_price=item["mark_price"],
                liquidation_price=item["liquidation_price"],
                leverage=item["leverage"],
                unrealized_pnl=item["unrealized_pnl"],
                unrealized_pnl_pct=item["unrealized_pnl_pct"],
                funding=0.0,
                margin=item["margin"],
                distance_to_liq_pct=item["distance_to_liq_pct"],
                is_demo=False,
            )
        )
    return result


@router.get("/risk", response_model=RiskOut)
async def risk(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> RiskOut:
    state = await paper_state(session, user.tenant_id)
    account = state["account"]
    return RiskOut(
        equity=account["equity"],
        risk_per_trade_pct=account["risk_pct"],
        max_risk_per_trade_pct=settings.risk_max_pct,
        leverage_default=account["leverage"],
        leverage_max=settings.leverage_max,
        max_portfolio_heat_pct=account["max_portfolio_heat_pct"],
        max_daily_loss_pct=account["max_daily_loss_pct"],
        max_drawdown_pct=account["max_drawdown_pct"],
        max_positions=account["max_positions"],
        portfolio_heat_pct=account["portfolio_heat_pct"],
        daily_pnl_pct=account["daily_pnl_pct"],
        drawdown_pct=account["drawdown_pct"],
    )


@router.post("/ai/chat", response_model=AIChatResponse)
async def ai_chat(request: AIChatRequest) -> AIChatResponse:
    started = time.perf_counter()
    symbol = request.symbol.upper()
    try:
        candidate, market = await evaluate_market(symbol, "1h")
    except Exception as exc:  # noqa: BLE001 - market data outage must be explicit
        content = (
            f"LIVE Binance недоступен ({type(exc).__name__}). "
            "Не подставляю demo-факты. Детерминированное ядро ответит после восстановления "
            "рыночных данных."
        )
        return AIChatResponse(
            content=content,
            provider_configured=settings.llm_configured,
            model=settings.llm_primary_model,
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    facts = candidate.facts
    profile = facts.get("profile") or {}
    conflict_text = "нет"
    if candidate.conflict is not None:
        conflict_text = (
            f"{candidate.conflict.htf_state.timeframe} "
            f"{candidate.conflict.htf_state.trend.value} vs "
            f"{candidate.conflict.ltf_state.timeframe} "
            f"{candidate.conflict.ltf_state.trend.value}"
        )
    trend_text = ", ".join(
        f"{state.timeframe}:{state.trend}" for state in market.states
    )
    facts_text = (
        f"LIVE Binance USDⓈ-M facts по {symbol}:\n"
        f"Цена: {float(facts.get('close', 0)):,.2f}\n"
        f"Контекст таймфреймов: {trend_text}\n"
        f"HTF 4h: {facts.get('htf')} · LTF 1h: {facts.get('ltf')}\n"
        f"Структура: trend={facts.get('trend')} · last_event={facts.get('last_event')}\n"
        f"Зоны: {facts.get('zones')} · active_zone={facts.get('active_zone')}\n"
        f"Профиль объёма: POC {float(profile.get('poc', 0)):,.2f} · "
        f"VAH {float(profile.get('vah', 0)):,.2f} · "
        f"VAL {float(profile.get('val', 0)):,.2f}\n"
        f"Решение ядра: {candidate.decision.value} · "
        f"confidence {candidate.confidence:.2f} · direction {candidate.direction}\n"
        f"Причины: {'; '.join(candidate.reasons) or 'нет'}\n"
        f"Конфликт: {conflict_text}\n"
    )

    if not settings.llm_configured:
        content = (
            "AI-провайдер не настроен: заполните LLM_PRIMARY_API_KEY. "
            "Ниже — детерминированные факты ядра.\n\n"
            f"{facts_text}\nВопрос пользователя: {request.message}"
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
        content = (
            f"AI временно недоступен ({type(exc).__name__}). "
            f"Детерминированные факты:\n{facts_text}"
        )
    finally:
        await client.close()

    return AIChatResponse(
        content=content,
        provider_configured=True,
        model=settings.llm_primary_model,
        latency_ms=int((time.perf_counter() - started) * 1000),
    )


@router.post("/kill-switch", response_model=KillSwitchResponse)
async def kill_switch(
    request: KillSwitchRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> KillSwitchResponse:
    result = await paper_kill_switch(
        session, user.tenant_id, request.scope, request.confirm
    )
    extra = ""
    if result["status"] == "accepted":
        exec_settings = await get_execution_settings(session, user.tenant_id)
        if exec_settings.mode == "live":
            await set_execution_mode(
                session, user.tenant_id, "paper", confirm="PAPER"
            )
            extra = " · LIVE disarmed"
        if request.scope == "flatten_all":
            closed_live, live_error = await flatten_live_positions(
                session, user.tenant_id
            )
            extra += f" · live closed {closed_live}"
            if live_error:
                extra += f" ({live_error})"
    return KillSwitchResponse(
        status=str(result["status"]),
        scope=request.scope,
        message=(
            f"Paper engine stopped · closed {result['closed']} · "
            f"rejected approvals {result['rejected']}{extra}"
            if result["status"] == "accepted"
            else "flatten_all requires confirm=true"
        ),
    )


@router.post("/backtests", response_model=BacktestResponse)
async def create_backtest(request: BacktestRequest) -> BacktestResponse:
    run_id = str(uuid.uuid4())
    result = run_local_backtest(
        settings.data_dir,
        request.symbol,
        request.timeframe,
        start=request.start,
        end=request.end,
        initial_equity=request.initial_equity,
        risk_pct=request.risk_pct,
        leverage=request.leverage,
    )
    if result is None:
        return BacktestResponse(
            id=run_id,
            status="no_data",
            message=(
                f"Нет локальных данных для {request.symbol} {request.timeframe}. "
                "Скачайте историю: python -m structurebreak_data.cli download."
            ),
        )
    metrics = BacktestMetricsOut(
        initial_equity=result.initial_equity,
        final_equity=result.final_equity,
        net_pnl=result.net_pnl,
        roi_pct=result.roi_pct,
        max_drawdown_pct=result.max_drawdown_pct,
        win_rate=result.win_rate,
        profit_factor=result.profit_factor,
        expectancy=result.expectancy,
        avg_r=result.avg_r,
        trades_count=len(result.trades),
        halted=result.halted,
        halt_reason=result.halt_reason,
    )
    trades = [
        BacktestTradeOut(
            symbol=trade.symbol,
            side=trade.side.value,
            entry_time=trade.entry_time,
            exit_time=trade.exit_time,
            entry_price=trade.entry_price,
            exit_price=trade.exit_price,
            qty=trade.qty,
            pnl=trade.pnl,
            pnl_pct=trade.pnl_pct,
            r_multiple=trade.r_multiple,
            exit_reason=trade.exit_reason,
            fees=trade.fees,
            funding=trade.funding,
            mae_r=trade.mae_r,
            mfe_r=trade.mfe_r,
        )
        for trade in result.trades[:50]
    ]
    return BacktestResponse(
        id=run_id,
        status="completed",
        message=(
            f"Baseline structure backtest: {len(result.trades)} trades. "
            "Not a full POI/MTF implementation yet."
        ),
        metrics=metrics,
        equity_curve=result.equity_curve,
        trades=trades,
    )


@router.get("/facts/{symbol}")
async def facts(symbol: str) -> dict:
    try:
        candidate, _ = await evaluate_market(symbol.upper(), "1h")
    except Exception:  # noqa: BLE001 - keep a deterministic fallback for integrations
        return demo_facts(symbol)
    return {
        **candidate.facts,
        "decision": candidate.decision.value,
        "confidence": candidate.confidence,
        "direction": candidate.direction,
        "reasons": candidate.reasons,
    }
