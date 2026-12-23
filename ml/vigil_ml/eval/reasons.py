"""Reason truth derived from the 16 features with the show_if rules in contracts/reason_codes.json.

Used for evaluating reasons instead of the generator's true_drivers. Feature names outside the 16
(such as anomaly_score) are not referenced by any show_if today; an unknown feature raises KeyError.
"""

import operator

from ..contracts import REASON_CODES

OPS = {"==": operator.eq, "!=": operator.ne, ">=": operator.ge, ">": operator.gt, "<=": operator.le, "<": operator.lt}


def _holds(cond: dict, features: dict) -> bool:
    if "all" in cond:
        return all(_holds(c, features) for c in cond["all"])
    if "any" in cond:
        return any(_holds(c, features) for c in cond["any"])
    return OPS[cond["op"]](features[cond["feature"]], cond["value"])


def reason_truth(features: dict) -> list[str]:
    """Reason codes whose show_if holds on these feature values, in contract order."""
    return [c["code"] for c in REASON_CODES["codes"] if _holds(c["show_if"], features)]
