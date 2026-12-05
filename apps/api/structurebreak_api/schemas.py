from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field
from structurebreak_core.models import Candle, VolumeProfile, Zone


class HealthOut(BaseModel):
    status: str
    app: str
    version: str
    environment: str
    database: bool
    llm_configured: bool


class CandleOut(BaseModel):
    time: int
    open: float
    high: float
    low: float
    close: float
    volume: float

    @classmethod
    def from_candle(cls, candle: Candle) -> CandleOut:
        return cls(
            time=int(candle.timestamp.timestamp()),
            open=candle.open,
            high=candle.high,
            low=candle.low,
            close=candle.close,
            volume=candle.volume,
        )


class ProfileBinOut(BaseModel):
    price_low: float
    price_high: float
    volume: float


class VolumeProfileOut(BaseModel):
    low: float
    high: float
    poc: float
    vah: float
    val: float
    total_volume: float
    hvn: list[float] = Field(default_factory=list)
    lvn: list[float] = Field(default_factory=list)
    bins: list[ProfileBinOut] = Field(default_factory=list)

    @classmethod
    def from_profile(cls, profile: VolumeProfile) -> VolumeProfileOut:
        return cls(
            low=profile.low,
            high=profile.high,
            poc=profile.poc,
            vah=profile.vah,
            val=profile.val,
            total_volume=profile.total_volume,
            hvn=profile.hvn,
            lvn=profile.lvn,
            bins=[
                ProfileBinOut(
                    price_low=item.price_low,
                    price_high=item.price_high,
                    volume=item.volume,
                )
                for item in profile.bins
            ],
        )


class ZoneOut(BaseModel):
    kind: str
    start_index: int
    end_index: int
    start_time: datetime
    end_time: datetime
    low: float
    high: float
    touches: int
    volume: float
    profile: VolumeProfileOut

    @classmethod
    def from_zone(cls, zone: Zone, profile: VolumeProfile) -> ZoneOut:
        return cls(
            kind=zone.kind,
            start_index=zone.start_index,
            end_index=zone.end_index,
            start_time=zone.start_time,
            end_time=zone.end_time,
            low=zone.low,
            high=zone.high,
            touches=zone.touches,
            volume=zone.volume,
            profile=VolumeProfileOut.from_profile(profile),
        )


class SymbolOut(BaseModel):
    symbol: str
    name: str
    kind: str = "usdm_perpetual"


class PositionOut(BaseModel):
    id: str
    symbol: str
    side: str
    qty: float
    entry_price: float
    mark_price: float
    liquidation_price: float
    leverage: int
    unrealized_pnl: float
    unrealized_pnl_pct: float
    funding: float
    margin: float
    distance_to_liq_pct: float
    is_demo: bool = True


class RiskOut(BaseModel):
    equity: float
    risk_per_trade_pct: float
    max_risk_per_trade_pct: float
    leverage_default: int
    leverage_max: int
    max_portfolio_heat_pct: float
    max_daily_loss_pct: float
    max_drawdown_pct: float
    max_positions: int
    portfolio_heat_pct: float
    daily_pnl_pct: float
    drawdown_pct: float


class AIChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    symbol: str = "BTCUSDT"
    context: dict[str, Any] = Field(default_factory=dict)


class AIChatResponse(BaseModel):
    content: str
    provider_configured: bool
    model: str
    latency_ms: int


class KillSwitchRequest(BaseModel):
    scope: Literal["pause_new_entries", "cancel_all", "flatten_all"] = "pause_new_entries"
    confirm: bool = False


class KillSwitchResponse(BaseModel):
    status: str
    scope: str
    message: str


class BacktestRequest(BaseModel):
    symbol: str = "BTCUSDT"
    timeframe: str = "1h"
    start: str | None = None
    end: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)


class BacktestResponse(BaseModel):
    id: str
    status: str
    message: str
