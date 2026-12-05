from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class Trend(StrEnum):
    BULL = "bull"
    BEAR = "bear"
    RANGE = "range"
    UNDEFINED = "undefined"


class Side(StrEnum):
    LONG = "long"
    SHORT = "short"


class SwingKind(StrEnum):
    HIGH = "high"
    LOW = "low"


class EventType(StrEnum):
    BOS = "bos"
    CHOCH = "choch"
    SWEEP = "sweep"


class Decision(StrEnum):
    AUTO = "auto"
    HITL = "hitl"
    NO_TRADE = "no_trade"


@dataclass(frozen=True, slots=True)
class Candle:
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0

    @property
    def body(self) -> float:
        return abs(self.close - self.open)

    @property
    def range(self) -> float:
        return self.high - self.low

    @property
    def is_bullish(self) -> bool:
        return self.close >= self.open


@dataclass(frozen=True, slots=True)
class Swing:
    index: int
    timestamp: datetime
    price: float
    kind: SwingKind
    confirmed_at: int
    prominence: float = 0.0


@dataclass(frozen=True, slots=True)
class StructureEvent:
    type: EventType
    direction: int  # +1 bullish, -1 bearish
    index: int
    timestamp: datetime
    price: float
    level: float
    description: str = ""


@dataclass
class StructureState:
    trend: Trend = Trend.UNDEFINED
    last_bos: StructureEvent | None = None
    last_choch: StructureEvent | None = None
    protected_high: Swing | None = None
    protected_low: Swing | None = None
    swings: list[Swing] = field(default_factory=list)
    events: list[StructureEvent] = field(default_factory=list)

    def recent_events(self, limit: int = 20) -> list[StructureEvent]:
        return self.events[-limit:]


@dataclass(frozen=True, slots=True)
class Zone:
    kind: str
    start_index: int
    end_index: int
    start_time: datetime
    end_time: datetime
    low: float
    high: float
    touches: int
    volume: float

    @property
    def midpoint(self) -> float:
        return (self.low + self.high) / 2

    @property
    def width(self) -> float:
        return self.high - self.low


@dataclass(frozen=True, slots=True)
class VolumeProfileBin:
    price_low: float
    price_high: float
    volume: float

    @property
    def price_mid(self) -> float:
        return (self.price_low + self.price_high) / 2


@dataclass
class VolumeProfile:
    low: float
    high: float
    bins: list[VolumeProfileBin]
    poc: float
    vah: float
    val: float
    total_volume: float
    hvn: list[float] = field(default_factory=list)
    lvn: list[float] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class TimeframeState:
    timeframe: str
    trend: Trend
    last_event: EventType | None = None
    confidence: float = 0.0


@dataclass(frozen=True, slots=True)
class Conflict:
    conflict_type: str
    severity: str  # low | medium | high
    htf_state: TimeframeState
    ltf_state: TimeframeState
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class SetupAssessment:
    decision: Decision
    confidence: float
    conflict: Conflict | None
    reasons: list[str] = field(default_factory=list)
