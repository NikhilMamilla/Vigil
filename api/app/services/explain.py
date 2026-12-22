"""Model drivers and rule-forced codes to reason texts. Pure functions."""

import operator

from app.config import REASONS, TIERS

OPS = {"==": operator.eq, ">=": operator.ge}
CODES = {c["code"]: c for c in REASONS["codes"]}
CODE_OF_FEATURE = {f: c["code"] for c in REASONS["codes"] for f in c["features"]}


def shows(code: str, features: dict) -> bool:
    """True only if the message is true for the actual feature values."""
    ((mode, conditions),) = CODES[code]["show_if"].items()
    results = (OPS[c["op"]](features[c["feature"]], c["value"]) for c in conditions)
    return all(results) if mode == "all" else any(results)


def driver_codes(drivers: list[dict]) -> list[str]:
    """Codes ordered by their summed positive contribution, largest first."""
    totals: dict[str, float] = {}
    for d in drivers:
        code = CODE_OF_FEATURE.get(d["feature"])
        if code and d["contribution"] > 0:
            totals[code] = totals.get(code, 0) + d["contribution"]
    return sorted(totals, key=lambda c: (-totals[c], c))


def reasons(features: dict, drivers: list[dict], forced: list[str], tier: str, lang: str) -> list[dict]:
    codes = dict.fromkeys([*forced, *driver_codes(drivers)])  # de-duplicates, keeps order
    shown = [c for c in codes if shows(c, features)][: TIERS["max_reasons"][tier]]
    return [{"code": c, "text": CODES[c].get(lang) or CODES[c]["en"]} for c in shown]
