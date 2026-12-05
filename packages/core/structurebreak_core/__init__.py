"""Deterministic core for StructureBreak.

The core owns all technical calculations: swings, market structure, liquidity
sweeps, consolidation zones, volume profile, risk sizing and liquidation
estimates. The AI layer must consume these facts and never replace them.
"""

from .config import RiskConfig, StrategyConfig, VolumeProfileConfig
from .conflicts import assess_setup, confidence_score, detect_conflict, detect_pair_conflict
from .models import (
    Candle,
    Conflict,
    Decision,
    EventType,
    SetupAssessment,
    Side,
    StructureEvent,
    StructureState,
    Swing,
    SwingKind,
    TimeframeState,
    Trend,
    VolumeProfile,
    VolumeProfileBin,
    Zone,
)
from .risk import (
    PositionSizing,
    liquidation_buffer,
    liquidation_price,
    pnl,
    position_size,
    risk_reward,
    roe,
)
from .structure import analyze_structure
from .swings import atr, detect_swings
from .volume_profile import (
    compute_volume_profile,
    detect_consolidation_zones,
    zone_volume_profile,
)

__all__ = [
    "Candle",
    "Conflict",
    "Decision",
    "EventType",
    "PositionSizing",
    "RiskConfig",
    "SetupAssessment",
    "Side",
    "StrategyConfig",
    "StructureEvent",
    "StructureState",
    "Swing",
    "SwingKind",
    "TimeframeState",
    "Trend",
    "VolumeProfile",
    "VolumeProfileBin",
    "VolumeProfileConfig",
    "Zone",
    "analyze_structure",
    "assess_setup",
    "atr",
    "compute_volume_profile",
    "confidence_score",
    "detect_conflict",
    "detect_pair_conflict",
    "detect_consolidation_zones",
    "detect_swings",
    "liquidation_buffer",
    "liquidation_price",
    "pnl",
    "position_size",
    "risk_reward",
    "roe",
    "zone_volume_profile",
]
