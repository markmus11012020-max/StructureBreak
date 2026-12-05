from __future__ import annotations

from pydantic import BaseModel, Field


class VolumeProfileConfig(BaseModel):
    bins: int = Field(default=150, ge=20, le=500)
    value_area: float = Field(default=0.70, ge=0.5, le=0.95)
    close_weight: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="0 = uniform volume across high-low, 1 = all volume at close bin",
    )
    min_zone_bars: int = Field(default=20, ge=5, le=500)
    max_zone_range_atr: float = Field(default=2.5, ge=0.3, le=8.0)


class RiskConfig(BaseModel):
    risk_per_trade_pct: float = Field(default=2.0, ge=0.1, le=5.0)
    max_risk_per_trade_pct: float = Field(default=5.0, ge=0.5, le=20.0)
    leverage_default: int = Field(default=10, ge=1, le=50)
    leverage_max: int = Field(default=15, ge=1, le=50)
    max_portfolio_heat_pct: float = Field(default=10.0, ge=0.5, le=50.0)
    max_daily_loss_pct: float = Field(default=10.0, ge=0.5, le=100.0)
    max_drawdown_pct: float = Field(default=20.0, ge=1.0, le=100.0)
    max_positions: int = Field(default=3, ge=1, le=20)
    liquidation_buffer_atr: float = Field(default=0.5, ge=0.0, le=5.0)


class StrategyConfig(BaseModel):
    symbols: list[str] = Field(default_factory=lambda: ["BTCUSDT", "PAXGUSDT"])
    global_timeframe: str = "1w"
    htf_timeframes: list[str] = Field(default_factory=lambda: ["1d", "4h", "1h"])
    ltf_timeframes: list[str] = Field(default_factory=lambda: ["15m", "5m"])
    execution_timeframe: str = "1m"

    swing_left: int = Field(default=2, ge=1, le=10)
    swing_right: int = Field(default=2, ge=1, le=10)
    swing_atr_filter: float = Field(default=0.5, ge=0.0, le=3.0)
    atr_period: int = Field(default=14, ge=5, le=100)

    bos_body_close: bool = True
    bos_buffer_atr: float = Field(default=0.1, ge=0.0, le=2.0)
    impulse_atr_mult: float = Field(default=1.2, ge=0.0, le=5.0)
    volume_mult: float = Field(default=1.5, ge=0.0, le=10.0)
    volume_lookback: int = Field(default=20, ge=5, le=200)

    choch_confirmation: str = "body_close"
    entry_mode: str = "limit_retracement"
    entry_retracement: float = Field(default=0.5, ge=0.0, le=1.0)
    entry_offset_atr: float = Field(default=0.1, ge=0.0, le=2.0)
    entry_expiry_bars: int = Field(default=30, ge=1, le=500)

    sl_mode: str = "absolute_swing"  # absolute_swing | local_swing | ltf_after_confirmation
    sl_buffer_atr: float = Field(default=0.3, ge=0.0, le=2.0)
    sl_min_ticks: int = Field(default=5, ge=1, le=1000)

    partial_tp: list[dict] = Field(
        default_factory=lambda: [
            {"rr": 2.0, "pct": 0.5},
            {"rr": 3.0, "pct": 0.25},
        ]
    )
    runner_pct: float = Field(default=0.25, ge=0.0, le=1.0)
    move_to_breakeven_after: str = "new_ltf_bos"
    trailing_mode: str = "structure"

    auto_threshold: float = Field(default=0.8, ge=0.0, le=1.0)
    hitl_threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    news_blackout_minutes: int = Field(default=30, ge=0, le=1440)

    volume_profile: VolumeProfileConfig = Field(default_factory=VolumeProfileConfig)
    risk: RiskConfig = Field(default_factory=RiskConfig)

    # Explicitly disabled per customer decision.
    moving_averages_enabled: bool = False
