from structurebreak_core.conflicts import assess_setup, confidence_score, detect_conflict
from structurebreak_core.models import Decision, TimeframeState, Trend


def test_conflict_between_htf_and_ltf() -> None:
    states = {
        "4h": TimeframeState("4h", Trend.BULL, confidence=0.8),
        "15m": TimeframeState("15m", Trend.BEAR, confidence=0.7),
    }
    conflict = detect_conflict(states)
    assert conflict is not None
    assert conflict.severity == "medium"


def test_conflict_between_4h_and_1h_pair() -> None:
    from structurebreak_core.conflicts import detect_pair_conflict

    conflict = detect_pair_conflict(
        TimeframeState("4h", Trend.BULL, confidence=0.8),
        TimeframeState("1h", Trend.BEAR, confidence=0.7),
    )
    assert conflict is not None
    assert conflict.conflict_type == "htf_bull_vs_ltf_bear"


def test_no_conflict_when_aligned() -> None:
    states = {
        "1d": TimeframeState("1d", Trend.BULL),
        "15m": TimeframeState("15m", Trend.BULL),
    }
    assert detect_conflict(states) is None


def test_confidence_and_decision_matrix() -> None:
    score = confidence_score(
        htf_aligned=True,
        ltf_confirmed=True,
        volume_profile_confirmed=True,
        poi_confluence=True,
        sweep_filter_passed=True,
        rr_ok=True,
        no_conflict=True,
    )
    assert score == 1.0
    auto = assess_setup(score, None)
    assert auto.decision is Decision.AUTO

    hitl = assess_setup(0.65, None)
    assert hitl.decision is Decision.HITL

    no_trade = assess_setup(0.4, None)
    assert no_trade.decision is Decision.NO_TRADE
