"""STUB scorer. Hand-picked weights, NOT a trained model.

STUB: exists so the app can be built before the real model. Delete at integration.
"""

import math

from app.config import FEATURES, TIERS
from app.db import IST
from app.scoring.engine import RuleResult

# STUB: invented fallback for payers with fewer than 5 payments.
STUB_POPULATION = {"median_amount": 500.0, "p90_amount": 3000.0, "usual_hour": 14.0}

# STUB weights: feature -> (weight, offset, cap); contribution = weight * clamp(value - offset, 0, cap)
STUB_WEIGHTS = {
    "is_first_payment_to_payee": (0.15, 0, 1),
    "req_pull": (0.20, 0, 1),
    "req_link": (0.15, 0, 1),
    "req_qr": (0.05, 0, 1),
    "payee_reports_30d": (0.10, 0, 3),
    "payee_risk_band": (0.10, 0, 3),
    "amount_ratio_median": (0.05, 1, 4),
    "amount_over_10k": (0.05, 0, 1),
    "high_value_new_payee": (0.10, 0, 1),
    "hour_deviation": (0.02, 2, 10),
    "payments_last_hour": (0.03, 0, 5),
    "active_call": (0.15, 0, 1),
    "call_minutes": (0.005, 0, 20),
}


def build_features(payment: dict, user_state: dict, payee_state: dict) -> dict:
    """STUB feature builder following contracts/features.json."""
    enough = user_state["n_payments"] >= 5
    base = user_state if enough else STUB_POPULATION
    amount = payment["amount_inr"]
    local = payment["timestamp"].astimezone(IST)
    gap = abs(local.hour + local.minute / 60 - base["usual_hour"]) % 24
    first_seen = payee_state["first_seen_ts"]
    age = (payment["timestamp"] - first_seen).total_seconds() / 86400 if first_seen else 0.0
    is_first = int(not user_state["has_paid_payee"])
    over_10k = int(amount >= 10000)
    values = [
        max(0.0, age),
        is_first,
        int(payment["request_type"] == "pull"),
        int(payment["request_type"] == "link"),
        int(payment["request_type"] == "qr"),
        payee_state["reports_30d"],
        payee_state["risk_band"],
        math.log1p(amount),
        amount / base["median_amount"],
        amount / base["p90_amount"],
        over_10k,
        min(gap, 24 - gap),
        user_state["payments_last_hour"],
        int(payment["active_call"]),
        payment["call_minutes"],
        over_10k * is_first,
    ]
    return dict(zip(FEATURES, values, strict=True))


def apply_rules(features: dict, payee_state: dict, risk: float) -> RuleResult:
    """STUB rules mirroring the rules in contracts/tiers.json."""
    fired = {
        "R_BLOCK_CONFIRMED_SCAM": payee_state["confirmed_scam"],
        "R_FLOOR_PULL_NEW_HIGH": bool(
            (features["req_pull"] or features["req_link"])
            and features["is_first_payment_to_payee"]
            and features["amount_over_10k"]
        ),
        "R_FLOOR_CALL_NEW_HIGH": bool(
            features["active_call"] and features["is_first_payment_to_payee"] and features["amount_over_10k"]
        ),
    }
    hit = [r for r in TIERS["rules"] if fired[r["id"]]]
    return RuleResult(
        risk=max([risk, *(r["risk_floor"] for r in hit)]),
        tier_floor="block" if fired["R_BLOCK_CONFIRMED_SCAM"] else "hold" if hit else None,
        rule_hits=[r["id"] for r in hit],
        forced_reasons=[code for r in hit for code in r["forced_reasons"]],
    )


class StubScorer:
    """STUB: additive score over the features, not a model."""

    def score(self, features: dict) -> tuple[float, list[dict]]:
        """STUB: returns (risk, drivers)."""
        drivers = [
            {"feature": name, "contribution": weight * min(max(features[name] - offset, 0), cap)}
            for name, (weight, offset, cap) in STUB_WEIGHTS.items()
        ]
        return min(1.0, sum(d["contribution"] for d in drivers)), drivers
