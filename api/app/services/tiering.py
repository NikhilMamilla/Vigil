"""Risk and rule floors to a tier. Pure functions."""

from app.config import REASONS, TIERS

ORDER = ["allow", "nudge", "hold", "block"]


def model_tier(risk: float) -> str:
    """Tier from the score alone, capped so a score never produces block."""
    if risk >= TIERS["hold_min"]:
        tier = "hold"
    elif risk >= TIERS["nudge_min"]:
        tier = "nudge"
    else:
        tier = "allow"
    return min(tier, TIERS["model_max_tier"], key=ORDER.index)


def decide(risk: float, tier_floor: str | None, rule_hits: list[str]) -> tuple[float, str]:
    floors = [r.get("risk_floor", 0) for r in TIERS["rules"] if r["id"] in rule_hits]
    risk = min(1.0, max(0.0, risk, *floors))
    tier = max(model_tier(risk), tier_floor or "allow", key=ORDER.index)
    return risk, tier


def hold_seconds(tier: str) -> int:
    return TIERS["hold_seconds"] if tier == "hold" else 0


def safe_action(tier: str) -> str:
    return REASONS["safe_action_by_tier"][tier]
