from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from structurebreak_core import EventType, TimeframeState, Trend
from structurebreak_engine import StrategyEngine

from .auth import get_current_user
from .market_routes import context as market_context
from .market_routes import fetch_klines
from .schemas import EngineEvaluationOut

router = APIRouter(
    prefix="/api/v1/engine",
    dependencies=[Depends(get_current_user)],
)


def _to_state(item) -> TimeframeState:
    return TimeframeState(
        timeframe=item.timeframe,
        trend=Trend(item.trend),
        last_event=EventType(item.last_event) if item.last_event else None,
        confidence=item.confidence,
    )


async def evaluate_market(symbol: str, timeframe: str = "1h"):
    candles = await fetch_klines(symbol, timeframe, 500)
    if not candles:
        raise HTTPException(status_code=502, detail="no live candles")
    market = await market_context(symbol)
    states = {item.timeframe: _to_state(item) for item in market.states}
    htf_name = {"15m": "4h", "5m": "4h", "1h": "4h", "4h": "1d", "1d": "1w"}.get(
        timeframe, "4h"
    )
    htf = states.get(htf_name) or states.get("4h") or states.get("1d")
    ltf = states.get(timeframe) or states.get("15m") or states.get("5m")
    candidate = StrategyEngine().evaluate(
        candles,
        symbol,
        timeframe,
        htf_state=htf,
        ltf_state=ltf,
    )
    return candidate, market


@router.get("/evaluate", response_model=EngineEvaluationOut)
async def evaluate(symbol: str = "BTCUSDT", timeframe: str = "1h") -> EngineEvaluationOut:
    candidate, _ = await evaluate_market(symbol, timeframe)
    conflict = None
    if candidate.conflict is not None:
        conflict = {
            "type": candidate.conflict.conflict_type,
            "severity": candidate.conflict.severity,
            "htf_timeframe": candidate.conflict.htf_state.timeframe,
            "htf_trend": candidate.conflict.htf_state.trend.value,
            "ltf_timeframe": candidate.conflict.ltf_state.timeframe,
            "ltf_trend": candidate.conflict.ltf_state.trend.value,
        }
    return EngineEvaluationOut(
        symbol=symbol,
        timeframe=timeframe,
        direction=candidate.direction,
        decision=candidate.decision.value,
        confidence=candidate.confidence,
        conflict=conflict,
        reasons=candidate.reasons,
        facts=candidate.facts,
        zones_count=len(candidate.zones),
        profile=candidate.facts.get("profile"),
    )
