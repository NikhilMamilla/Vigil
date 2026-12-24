"""Hard rules from contracts/tiers.json. They run after the model and can only raise the risk.

Readings: tier_floor is None when no rule fires; forced_reasons are concatenated in rule order and
de-duplicated. Filtering forced reasons by show_if and capping by tier is left to the API, which
does it for all reasons (docs/ARCHITECTURE.md, Flow step 5).
"""

from dataclasses import dataclass

from .contracts import TIERS

TIER_ORDER = ("allow", "nudge", "hold", "block")

# Predicates for each rule's "when" in contracts/tiers.json.
PREDICATES = {
    "R_BLOCK_CONFIRMED_SCAM": lambda f, p: bool(p.get("confirmed_scam")),
    "R_FLOOR_PULL_NEW_HIGH": lambda f, p: bool(
        (f["req_pull"] or f["req_link"]) and f["is_first_payment_to_payee"] and f["amount_over_10k"]
    ),
    "R_FLOOR_CALL_NEW_HIGH": lambda f, p: bool(
        f["active_call"] and f["is_first_payment_to_payee"] and f["amount_over_10k"]
    ),
}
_unknown = {r["id"] for r in TIERS["rules"]} - set(PREDICATES)
if _unknown:
    raise RuntimeError(f"contracts/tiers.json has rules without an implementation: {sorted(_unknown)}")


@dataclass
class RuleResult:
    risk: float
    tier_floor: str | None
    rule_hits: list[str]
    forced_reasons: list[str]


def apply_rules(features: dict, payee_state: dict, risk: float) -> RuleResult:
    hits = [r for r in TIERS["rules"] if PREDICATES[r["id"]](features, payee_state)]
    reasons: list[str] = []
    for r in hits:
        reasons += [c for c in r["forced_reasons"] if c not in reasons]
    return RuleResult(
        risk=max([float(risk), *(float(r["risk_floor"]) for r in hits)]),
        tier_floor=max((r["tier_floor"] for r in hits), key=TIER_ORDER.index, default=None),
        rule_hits=[r["id"] for r in hits],
        forced_reasons=reasons,
    )
