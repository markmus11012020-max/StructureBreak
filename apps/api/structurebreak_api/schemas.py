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
    notifications_configured: bool = False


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


class TickerOut(BaseModel):
    symbol: str
    last_price: float
    change_pct: float
    high: float
    low: float
    volume: float
    quote_volume: float
    timestamp: datetime


class MarketStateOut(BaseModel):
    timeframe: str
    trend: str
    last_event: str | None = None
    confidence: float


class MarketConflictOut(BaseModel):
    conflict_type: str
    severity: str
    htf_timeframe: str
    htf_trend: str
    ltf_timeframe: str
    ltf_trend: str


class MarketContextOut(BaseModel):
    symbol: str
    states: list[MarketStateOut]
    conflict: MarketConflictOut | None = None
    updated_at: datetime


class EngineEvaluationOut(BaseModel):
    symbol: str
    timeframe: str
    direction: str | None = None
    decision: str
    confidence: float
    conflict: dict[str, Any] | None = None
    reasons: list[str] = Field(default_factory=list)
    facts: dict[str, Any] = Field(default_factory=dict)
    zones_count: int = 0
    profile: dict[str, Any] | None = None


class PaperAccountOut(BaseModel):
    id: str
    initial_equity: float
    equity: float
    peak_equity: float
    open_pnl: float
    realized_pnl: float
    daily_pnl_pct: float
    drawdown_pct: float
    risk_pct: float
    leverage: int
    rr: float
    timeframe: str
    is_running: bool
    halted: bool
    halt_reason: str = ""
    portfolio_heat_pct: float
    max_positions: int
    max_portfolio_heat_pct: float
    max_daily_loss_pct: float
    max_drawdown_pct: float
    last_cycle_at: datetime | None = None
    last_error: str | None = None


class PaperPositionOut(BaseModel):
    id: str
    symbol: str
    side: str
    qty: float
    entry_price: float
    stop_price: float
    take_profit: float
    mark_price: float
    liquidation_price: float
    leverage: int
    margin: float
    unrealized_pnl: float
    unrealized_pnl_pct: float
    distance_to_liq_pct: float
    opened_at: datetime


class PaperTradeOut(BaseModel):
    id: str
    symbol: str
    side: str
    entry_price: float
    exit_price: float
    qty: float
    pnl: float
    pnl_pct: float
    r_multiple: float
    fees: float
    reason: str
    opened_at: datetime
    closed_at: datetime


class PaperApprovalOut(BaseModel):
    id: str
    symbol: str
    timeframe: str
    side: str
    status: str
    confidence: float
    reasons: list[str] = Field(default_factory=list)
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    expires_at: datetime | None = None


class PaperStatsOut(BaseModel):
    trades_count: int = 0
    win_rate: float = 0.0
    profit_factor: float = 0.0
    avg_r: float = 0.0
    total_pnl: float = 0.0


class PaperStateOut(BaseModel):
    account: PaperAccountOut
    positions: list[PaperPositionOut] = Field(default_factory=list)
    approvals: list[PaperApprovalOut] = Field(default_factory=list)
    trades: list[PaperTradeOut] = Field(default_factory=list)
    stats: PaperStatsOut = Field(default_factory=PaperStatsOut)


class PaperSettingsRequest(BaseModel):
    risk_pct: float | None = Field(default=None, ge=0.5, le=5.0)
    leverage: int | None = Field(default=None, ge=1, le=20)
    rr: float | None = Field(default=None, ge=1.0, le=5.0)
    timeframe: str | None = None


class PaperResetRequest(BaseModel):
    confirm: bool = False
    initial_equity: float | None = Field(default=None, ge=100.0, le=1_000_000.0)


class ExecutionStateOut(BaseModel):
    mode: str
    armed_at: datetime | None = None
    live_connected: bool = False
    live_label: str | None = None
    live_testnet: bool | None = None
    max_notional_usdt: float = 100.0
    pending_live_approvals: int = 0
    open_live_positions: int = 0
    last_error: str | None = None


class ExecutionModeRequest(BaseModel):
    mode: Literal["paper", "live"]
    confirm: str = ""
    totp_code: str | None = None
    max_notional_usdt: float | None = Field(default=None, ge=10.0, le=1000.0)


class ExecutionCloseRequest(BaseModel):
    symbol: str = Field(min_length=3, max_length=32)


class DataCoverageOut(BaseModel):
    symbol: str
    timeframe: str
    files: int
    rows: int
    start: datetime
    end: datetime


class DataDownloadRequest(BaseModel):
    symbol: str = "BTCUSDT"
    timeframe: str = "1h"
    start: str = Field(pattern=r"^\d{4}-\d{2}$")
    end: str = Field(pattern=r"^\d{4}-\d{2}$")


class DataJobOut(BaseModel):
    id: str
    symbol: str
    timeframe: str
    start: str
    end: str
    status: str
    progress: float
    error: str | None = None
    created_at: datetime
    updated_at: datetime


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


class ApprovalCreateRequest(BaseModel):
    action: str
    reason: str
    payload: dict[str, Any] = Field(default_factory=dict)
    requested_by: str = "ai"
    ttl_seconds: int | None = None


class ApprovalDecisionRequest(BaseModel):
    actor: str = "owner"


class ApprovalOut(BaseModel):
    id: str
    action: str
    reason: str
    payload: dict[str, Any]
    status: str
    requested_by: str
    created_at: datetime
    expires_at: datetime | None
    approved_by: str | None
    result: dict[str, Any]

    @classmethod
    def from_request(cls, request: Any) -> ApprovalOut:
        return cls(
            id=request.id,
            action=request.action.value,
            reason=request.reason,
            payload=request.payload,
            status=request.status.value,
            requested_by=request.requested_by,
            created_at=request.created_at,
            expires_at=request.expires_at,
            approved_by=request.approved_by,
            result=request.result,
        )


class BacktestRequest(BaseModel):
    symbol: str = "BTCUSDT"
    timeframe: str = "1h"
    start: str | None = None
    end: str | None = None
    initial_equity: float = 10_000.0
    risk_pct: float = 2.0
    leverage: int = 10
    config: dict[str, Any] = Field(default_factory=dict)


class BacktestTradeOut(BaseModel):
    symbol: str
    side: str
    entry_time: datetime
    exit_time: datetime
    entry_price: float
    exit_price: float
    qty: float
    pnl: float
    pnl_pct: float
    r_multiple: float
    exit_reason: str
    fees: float
    funding: float = 0.0
    mae_r: float
    mfe_r: float


class BacktestMetricsOut(BaseModel):
    initial_equity: float
    final_equity: float
    net_pnl: float
    roi_pct: float
    max_drawdown_pct: float
    win_rate: float
    profit_factor: float
    expectancy: float
    avg_r: float
    trades_count: int
    halted: bool = False
    halt_reason: str = ""


class BacktestResponse(BaseModel):
    id: str
    status: str
    message: str
    metrics: BacktestMetricsOut | None = None
    equity_curve: list[dict[str, Any]] = Field(default_factory=list)
    trades: list[BacktestTradeOut] = Field(default_factory=list)
