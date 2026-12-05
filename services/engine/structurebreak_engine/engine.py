from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from structurebreak_core import (
    Candle,
    Conflict,
    Decision,
    EventType,
    StrategyConfig,
    StructureState,
    TimeframeState,
    Trend,
    VolumeProfile,
    Zone,
    analyze_structure,
    assess_setup,
    atr,
    compute_volume_profile,
    confidence_score,
    detect_consolidation_zones,
    detect_pair_conflict,
    zone_volume_profile,
)


def _active_zone(
    zones: list[Zone],
    candles: list[Candle],
    price: float,
    atr_value: float,
    lookback: int = 240,
) -> Zone | None:
    """Nearest recent consolidation zone that price can still interact with."""
    recent = [zone for zone in zones if zone.end_index >= len(candles) - lookback]
    if not recent:
        return None
    zone = min(recent, key=lambda item: abs(item.midpoint - price))
    max_distance = max(atr_value * 3.0, price * 0.02)
    if abs(zone.midpoint - price) > max_distance:
        return None
    return zone


@dataclass
class SignalCandidate:
    symbol: str
    timeframe: str
    timestamp: datetime
    direction: str | None
    decision: Decision
    confidence: float
    conflict: Conflict | None
    reasons: list[str] = field(default_factory=list)
    structure: StructureState | None = None
    zones: list[Zone] = field(default_factory=list)
    profile: VolumeProfile | None = None
    facts: dict[str, Any] = field(default_factory=dict)


class StrategyEngine:
    """Deterministic strategy facade.

    The engine produces facts and a decision. It never places orders; execution
    is a separate service. The AI layer consumes `SignalCandidate` and explains
    it to the operator.
    """

    def __init__(self, config: StrategyConfig | None = None) -> None:
        self.config = config or StrategyConfig()

    def evaluate(
        self,
        candles: list[Candle],
        symbol: str,
        timeframe: str = "1h",
        *,
        htf_state: TimeframeState | None = None,
        ltf_state: TimeframeState | None = None,
        news_blackout: bool = False,
        risk_ok: bool = True,
    ) -> SignalCandidate:
        if not candles:
            raise ValueError("candles must not be empty")

        structure = analyze_structure(candles, self.config)
        zones = detect_consolidation_zones(
            candles,
            min_zone_bars=self.config.volume_profile.min_zone_bars,
            max_zone_range_atr=self.config.volume_profile.max_zone_range_atr,
        )
        last = candles[-1]
        atr_values = atr(candles, self.config.atr_period)
        atr_value = atr_values[-1] if atr_values else max(last.high - last.low, 1e-9)
        active_zone = _active_zone(zones, candles, last.close, atr_value)

        profile: VolumeProfile | None = None
        profile_source = "recent_range"
        if active_zone is not None:
            profile = zone_volume_profile(
                candles,
                active_zone,
                bins=self.config.volume_profile.bins,
                value_area=self.config.volume_profile.value_area,
                close_weight=self.config.volume_profile.close_weight,
            )
            profile_source = "active_zone"
        else:
            segment = candles[-min(240, len(candles)) :]
            profile = compute_volume_profile(
                segment,
                bins=self.config.volume_profile.bins,
                value_area=self.config.volume_profile.value_area,
                close_weight=self.config.volume_profile.close_weight,
            )

        direction: str | None = None
        if structure.trend is Trend.BULL:
            direction = "long"
        elif structure.trend is Trend.BEAR:
            direction = "short"

        ltf = ltf_state or TimeframeState(
            timeframe=timeframe,
            trend=structure.trend,
            last_event=structure.events[-1].type if structure.events else None,
            confidence=0.7 if structure.events else 0.3,
        )
        htf = htf_state or TimeframeState(
            timeframe="4h",
            trend=structure.trend,
            last_event=structure.last_bos.type if structure.last_bos else None,
            confidence=0.7 if structure.last_bos else 0.3,
        )
        conflict = detect_pair_conflict(htf, ltf)

        last_event = structure.events[-1] if structure.events else None
        recent_sweep = bool(
            last_event
            and last_event.type is EventType.SWEEP
            and last_event.index >= len(candles) - 5
        )
        profile_confirmed = bool(
            profile
            and profile.val <= last.close <= profile.vah
            and abs(last.close - profile.poc) <= max((profile.vah - profile.val) * 0.2, 1e-9)
        )
        zone_buffer = atr_value * 0.25
        poi_confluence = bool(
            active_zone is not None
            and active_zone.low - zone_buffer <= last.close <= active_zone.high + zone_buffer
        )
        ltf_confirmed = bool(
            structure.last_bos
            and (structure.last_bos.direction == (1 if direction == "long" else -1))
        )
        htf_aligned = htf.trend is structure.trend and structure.trend is not Trend.UNDEFINED

        confidence = confidence_score(
            htf_aligned=htf_aligned,
            ltf_confirmed=ltf_confirmed,
            volume_profile_confirmed=profile_confirmed,
            poi_confluence=poi_confluence,
            sweep_filter_passed=not recent_sweep,
            rr_ok=True,
            no_conflict=conflict is None,
        )
        assessment = assess_setup(
            confidence,
            conflict,
            risk_ok=risk_ok,
            news_blackout=news_blackout,
            auto_threshold=self.config.auto_threshold,
            hitl_threshold=self.config.hitl_threshold,
        )

        facts = {
            "symbol": symbol,
            "timeframe": timeframe,
            "close": last.close,
            "atr": atr_value,
            "trend": structure.trend.value,
            "last_event": last_event.type.value if last_event else None,
            "zones": len(zones),
            "profile_source": profile_source,
            "active_zone": {
                "low": active_zone.low,
                "high": active_zone.high,
                "touches": active_zone.touches,
            }
            if active_zone
            else None,
            "profile": {
                "poc": profile.poc,
                "vah": profile.vah,
                "val": profile.val,
                "total_volume": profile.total_volume,
            }
            if profile
            else None,
            "htf": htf.trend.value,
            "ltf": ltf.trend.value,
            "conflict": conflict.conflict_type if conflict else None,
            "recent_sweep": recent_sweep,
            "profile_confirmed": profile_confirmed,
            "poi_confluence": poi_confluence,
        }
        return SignalCandidate(
            symbol=symbol,
            timeframe=timeframe,
            timestamp=last.timestamp,
            direction=direction,
            decision=assessment.decision,
            confidence=confidence,
            conflict=conflict,
            reasons=assessment.reasons,
            structure=structure,
            zones=zones,
            profile=profile,
            facts=facts,
        )
