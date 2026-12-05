from structurebreak_ai import AIAgent, FactsPack


def test_facts_prompt_contains_profile_and_conflict() -> None:
    facts = FactsPack(
        symbol="BTCUSDT",
        price=90_000,
        trend="bull",
        last_event="bos",
        profile={"poc": 89_500, "vah": 90_200, "val": 88_900},
        conflict={"type": "htf_bull_vs_ltf_bear"},
    )
    prompt = facts.to_prompt()
    assert "POC=89500" in prompt
    assert "htf_bull_vs_ltf_bear" in prompt


def test_agent_cannot_execute_and_reports_unconfigured() -> None:
    agent = AIAgent("https://example.invalid", "", "test-model")
    assert not agent.configured
    proposal = agent.propose_action("pause_new_entries", "conflict")
    assert proposal.status == "pending"
    assert proposal.action == "pause_new_entries"
