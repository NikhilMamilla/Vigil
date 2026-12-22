import pytest

from app.services import tiering

BLOCK, FLOOR = "R_BLOCK_CONFIRMED_SCAM", "R_FLOOR_PULL_NEW_HIGH"


@pytest.mark.parametrize(("risk", "tier"), [
    (0, "allow"), (0.2999, "allow"), (0.30, "nudge"), (0.5999, "nudge"), (0.60, "hold"), (0.99, "hold"), (1, "hold"),
])
def test_thresholds_and_score_alone_never_blocks(risk, tier):
    assert tiering.decide(risk, None, []) == (risk, tier)


def test_block_rule_raises_low_risk_to_its_floor():
    assert tiering.decide(0.05, "block", [BLOCK]) == (0.90, "block")
    assert tiering.decide(0.97, "block", [BLOCK]) == (0.97, "block")


def test_hold_rule_raises_risk_and_tier():
    assert tiering.decide(0.10, "hold", [FLOOR]) == (0.60, "hold")


def test_block_wins_when_both_rules_fire():
    assert tiering.decide(0.10, "block", [BLOCK, FLOOR]) == (0.90, "block")


def test_hold_seconds_and_safe_action():
    tiers = ["allow", "nudge", "hold", "block"]
    assert [tiering.hold_seconds(t) for t in tiers] == [0, 0, 60, 0]
    assert [tiering.safe_action(t) for t in tiers] == ["proceed", "proceed", "cancel", "call_bank"]
