from __future__ import annotations

from collections.abc import Mapping

from .models import (
    Conflict,
    Decision,
    SetupAssessment,
    TimeframeState,
    Trend,
)

_TF_ORDER = ("1w", "1d", "4h", "1h", "15m", "5m")


def _first_defined(states: Mapping[str, TimeframeState], names: tuple[str, ...]) -> TimeframeState | None:
    for name in names:
        state = states.get(name)
        if state is not None and state.trend is not Trend.UNDEFINED:
            return state
    return None


def detect_conflict(states: Mapping[str, TimeframeState]) -> Conflict | None:
    """Detect a higher-timeframe vs lower-timeframe contradiction.

    The rule is deliberately simple and deterministic. The AI layer receives
    the resulting Conflict object and explains it; it never changes the state.
    """
    htf = _first_defined(states, ("1w", "1d", "4h", "1h"))
    ltf = _first_defined(states, ("15m", "5m"))
    if htf is None or ltf is None:
        defined = [
            state
            for state in states.values()
            if state.trend is not Trend.UNDEFINED
        ]
        if len(defined) < 2:
            return None
        defined.sort(
            key=lambda state: _TF_ORDER.index(state.timeframe)
            if state.timeframe in _TF_ORDER
            else len(_TF_ORDER)
        )
        htf, ltf = defined[0], defined[-1]
    return detect_pair_conflict(htf, ltf)


def detect_pair_conflict(
    htf: TimeframeState, ltf: TimeframeState
) -> Conflict | None:
    """Compare an explicit HTF/LTF pair (for example 4h vs 1h)."""
    if htf.trend is Trend.UNDEFINED or ltf.trend is Trend.UNDEFINED:
        return None
    if htf.trend is ltf.trend:
        return None
    if {htf.trend, ltf.trend} == {Trend.BULL, Trend.BEAR}:
        severity = "high" if htf.timeframe in {"1w", "1d"} else "medium"
        return Conflict(
            conflict_type=f"htf_{htf.trend.value}_vs_ltf_{ltf.trend.value}",
            severity=severity,
            htf_state=htf,
            ltf_state=ltf,
            evidence={
                "htf_timeframe": htf.timeframe,
                "ltf_timeframe": ltf.timeframe,
                "rule": "higher timeframe and lower timeframe disagree",
            },
        )
    return None


def confidence_score(
    *,
    htf_aligned: bool,
    ltf_confirmed: bool,
    volume_profile_confirmed: bool,
    poi_confluence: bool,
    sweep_filter_passed: bool,
    rr_ok: bool,
    no_conflict: bool,
) -> float:
    """Weighted deterministic confidence in [0, 1]."""
    weights = (
        (0.22, htf_aligned),
        (0.22, ltf_confirmed),
        (0.16, volume_profile_confirmed),
        (0.12, poi_confluence),
        (0.10, sweep_filter_passed),
        (0.10, rr_ok),
        (0.08, no_conflict),
    )
    return max(0.0, min(1.0, sum(weight for weight, ok in weights if ok)))


def assess_setup(
    confidence: float,
    conflict: Conflict | None,
    *,
    risk_ok: bool = True,
    news_blackout: bool = False,
    auto_threshold: float = 0.80,
    hitl_threshold: float = 0.50,
) -> SetupAssessment:
    """Map confidence/conflict to AUTO, HITL or NO_TRADE."""
    reasons: list[str] = []
    if not risk_ok:
        reasons.append("risk checks failed")
        return SetupAssessment(Decision.NO_TRADE, confidence, conflict, reasons)
    if confidence < hitl_threshold:
        reasons.append(f"confidence {confidence:.2f} below hitl threshold {hitl_threshold:.2f}")
        return SetupAssessment(Decision.NO_TRADE, confidence, conflict, reasons)
    if conflict is not None:
        reasons.append(f"HTF/LTF conflict: {conflict.conflict_type}")
        return SetupAssessment(Decision.HITL, confidence, conflict, reasons)
    if news_blackout:
        reasons.append("news blackout window")
        return SetupAssessment(Decision.HITL, confidence, conflict, reasons)
    if confidence < auto_threshold:
        reasons.append(f"confidence {confidence:.2f} below auto threshold {auto_threshold:.2f}")
        return SetupAssessment(Decision.HITL, confidence, conflict, reasons)
    reasons.append("all confirmations aligned")
    return SetupAssessment(Decision.AUTO, confidence, conflict, reasons)
