"""Feature building for serving (one payment) and training (a whole frame), sharing one formula.

Readings of the contract (contracts/features.json, docs/ARCHITECTURE.md):
- Hours are IST hour + minute / 60, the same resolution the API uses for usual_hour.
- A payer with n_payments below 5 (or None) uses population median_amount, p90_amount and usual_hour;
  any single None among those values also falls back to the population value.
- payments_last_hour, has_paid_payee, reports_30d and risk_band default to 0 / False when None.
- first_seen_ts None means a brand-new payee: payee_age_days = 0. A negative age is clamped to 0.
- In training, payee_created_ts from the generator stands in for first_seen_ts.
- user_state for training is computed like the API does: the payer's previous (up to) 30 payments
  strictly earlier than the payment, median and linear-interpolated p90, circular mean hour, and
  payments strictly within the preceding 60 minutes.
"""

import json
import os
import warnings
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from .contracts import FEATURE_NAMES, FEATURES, REQUEST_TYPES

IST = timezone(timedelta(hours=5, minutes=30))
IST_OFFSET = 19_800
DAY = 86_400
MIN_HISTORY = 5
WINDOW = 30
INT_FEATURES = {f["name"] for f in FEATURES["features"] if f["type"].startswith("int")}
POPULATION_KEYS = ("median_amount", "p90_amount", "usual_hour")


@lru_cache(maxsize=None)
def _read_population(path: str) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    missing = [k for k in POPULATION_KEYS if not isinstance(data.get(k), (int, float))]
    if missing:
        raise ValueError(f"population.json at {path} is missing numeric keys: {missing}")
    return {k: float(data[k]) for k in POPULATION_KEYS}


def load_population() -> dict:
    """Population stats from VIGIL_MODEL_DIR/population.json (default ml/artifacts), cached per path."""
    path = Path(os.environ.get("VIGIL_MODEL_DIR", "ml/artifacts")) / "population.json"
    if not path.is_file():
        raise FileNotFoundError(
            f"population.json not found at {path.resolve()}. Run `python -m vigil_ml.population` "
            "or set VIGIL_MODEL_DIR to the model artifact directory."
        )
    return _read_population(str(path.resolve()))


def circular_mean_hour(hours) -> float:
    a = np.asarray(hours, dtype=np.float64) * (2 * np.pi / 24)
    return float(np.arctan2(np.sin(a).sum(), np.cos(a).sum()) * 24 / (2 * np.pi) % 24)


def _check_request_types(rq) -> None:
    bad = set(np.unique(np.asarray(rq, dtype=object))) - set(REQUEST_TYPES)
    if bad:
        raise ValueError(f"Unknown request_type {sorted(map(str, bad))}; expected one of {REQUEST_TYPES}")


def _compute(amount, rq, age_days, is_first, reports, band, median, p90, usual_hour,
             local_hour, plh, call, minutes) -> dict:
    """The 16 features from already-resolved inputs (numpy arrays). Single source of the formulas."""
    over_10k = (amount >= 10_000).astype(np.int64)
    d = np.abs(local_hour - usual_hour) % 24
    out = {
        "payee_age_days": np.maximum(0.0, age_days),
        "is_first_payment_to_payee": is_first.astype(np.int64),
        "req_pull": (rq == "pull").astype(np.int64),
        "req_link": (rq == "link").astype(np.int64),
        "req_qr": (rq == "qr").astype(np.int64),
        "payee_reports_30d": reports.astype(np.int64),
        "payee_risk_band": band.astype(np.int64),
        "log_amount": np.log1p(amount),
        "amount_ratio_median": amount / median,
        "amount_ratio_p90": amount / p90,
        "amount_over_10k": over_10k,
        "hour_deviation": np.minimum(d, 24 - d),
        "payments_last_hour": plh.astype(np.int64),
        "active_call": call.astype(np.int64),
        "call_minutes": minutes.astype(np.float64),
        "high_value_new_payee": over_10k * is_first.astype(np.int64),
    }
    return {k: out[k] for k in FEATURE_NAMES}


def build_features(payment: dict, user_state: dict, payee_state: dict) -> dict:
    """The 16 contract features for one payment. Inputs are plain dicts (docs/ARCHITECTURE.md)."""
    ts: datetime = payment["timestamp"]
    if not isinstance(ts, datetime) or ts.utcoffset() is None:
        raise ValueError("payment['timestamp'] must be a timezone-aware datetime")
    _check_request_types([payment["request_type"]])
    local = ts.astimezone(IST)

    enough = (user_state.get("n_payments") or 0) >= MIN_HISTORY
    base = {}
    for key in POPULATION_KEYS:
        value = user_state.get(key) if enough else None
        base[key] = float(value) if value is not None else load_population()[key]

    first_seen = payee_state.get("first_seen_ts")
    age = 0.0 if first_seen is None else (ts - first_seen).total_seconds() / DAY

    f = _compute(
        amount=np.array([float(payment["amount_inr"])]),
        rq=np.array([payment["request_type"]], dtype=object),
        age_days=np.array([age]),
        is_first=np.array([not bool(user_state.get("has_paid_payee") or False)]),
        reports=np.array([payee_state.get("reports_30d") or 0]),
        band=np.array([payee_state.get("risk_band") or 0]),
        median=np.array([base["median_amount"]]),
        p90=np.array([base["p90_amount"]]),
        usual_hour=np.array([base["usual_hour"]]),
        local_hour=np.array([local.hour + local.minute / 60]),
        plh=np.array([user_state.get("payments_last_hour") or 0]),
        call=np.array([bool(payment.get("active_call"))]),
        minutes=np.array([float(payment.get("call_minutes") or 0.0)]),
    )
    return {k: int(v[0]) if k in INT_FEATURES else float(v[0]) for k, v in f.items()}


def to_epoch(iso: pd.Series) -> np.ndarray:
    """ISO-8601 strings with offset to epoch seconds (fast path for the generator's +05:30 strings)."""
    s = iso.astype(str)
    if s.str.endswith("+05:30").all():
        local = pd.to_datetime(s.str.slice(0, 19), format="%Y-%m-%dT%H:%M:%S")
        return local.astype("int64").to_numpy() // 10**9 - IST_OFFSET
    return pd.to_datetime(s, utc=True, format="ISO8601").astype("int64").to_numpy() // 10**9


def build_features_frame(payments: pd.DataFrame, users: pd.DataFrame | None = None,
                         population: dict | None = None, return_state: bool = False):
    """Vectorised build_features over a payments frame (generator schema), point-in-time correct.

    users is accepted for interface symmetry and deliberately unused: user_state comes only from each
    payer's earlier payments, never from users.parquet baselines (which summarise the whole period).
    Label and diagnostic columns (label_fraud, scenario, true_drivers, payee_confirmed_scam) are never read.
    With return_state=True also returns the derived user_state columns (n_payments etc.).
    """
    del users
    pop = population or load_population()
    rq = payments["request_type"].to_numpy(dtype=object)
    _check_request_types(rq)
    n = len(payments)
    ts = to_epoch(payments["timestamp"])
    amount = payments["amount_inr"].to_numpy(dtype=np.float64)
    payer = pd.factorize(payments["payer_id"])[0].astype(np.int64)

    order = np.lexsort((ts, payer))
    key = payer[order] * 10**11 + ts[order]
    pos = np.searchsorted(key, key, "left")  # first row of this payer at this exact time
    group_start = np.searchsorted(key, payer[order] * 10**11, "left")
    plh_s = pos - np.searchsorted(key, key - 3600, "right")
    win_start = np.maximum(group_start, pos - WINDOW)
    count_s = pos - win_start

    amt_s = amount[order]
    local_s = (ts[order] + IST_OFFSET) % DAY
    hour_s = local_s // 3600 + (local_s % 3600) // 60 / 60
    med_s = np.full(n, np.nan)
    p90_s = np.full(n, np.nan)
    usual_s = np.full(n, np.nan)
    offsets = np.arange(-WINDOW, 0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # all-NaN rows for payers with no history
        for lo in range(0, n, 100_000):
            hi = min(n, lo + 100_000)
            idx = pos[lo:hi, None] + offsets
            valid = idx >= win_start[lo:hi, None]
            idx = np.where(valid, idx, 0)
            a = np.where(valid, amt_s[idx], np.nan)
            med_s[lo:hi] = np.nanmedian(a, axis=1)
            p90_s[lo:hi] = np.nanpercentile(a, 90, axis=1, method="linear")
            ang = hour_s[idx] * (2 * np.pi / 24)
            usual_s[lo:hi] = np.arctan2(np.where(valid, np.sin(ang), 0).sum(1),
                                        np.where(valid, np.cos(ang), 0).sum(1)) * 24 / (2 * np.pi) % 24

    def unsort(x):
        out = np.empty_like(x)
        out[order] = x
        return out

    count, plh = unsort(count_s), unsort(plh_s)
    enough = count >= MIN_HISTORY
    median = np.where(enough, unsort(med_s), pop["median_amount"])
    p90 = np.where(enough, unsort(p90_s), pop["p90_amount"])
    usual = np.where(enough, unsort(usual_s), pop["usual_hour"])

    pair_first = pd.Series(ts).groupby([payer, payments["payee_id"].to_numpy()]).transform("min").to_numpy()
    has_paid = pair_first < ts

    created = payments.get("payee_created_ts")
    age = np.zeros(n) if created is None else (ts - to_epoch(created)) / DAY
    local = (ts + IST_OFFSET) % DAY
    f = _compute(
        amount=amount, rq=rq, age_days=age, is_first=~has_paid,
        reports=payments["payee_reports_30d"].to_numpy(), band=payments["payee_risk_band"].to_numpy(),
        median=median, p90=p90, usual_hour=usual,
        local_hour=local // 3600 + (local % 3600) // 60 / 60, plh=plh,
        call=payments["active_call"].to_numpy(dtype=bool), minutes=payments["call_minutes"].to_numpy(),
    )
    frame = pd.DataFrame(f, index=payments.index)
    if not return_state:
        return frame
    state = pd.DataFrame({"n_payments": count, "payments_last_hour": plh, "has_paid_payee": has_paid,
                          "median_amount": median, "p90_amount": p90, "usual_hour": usual}, index=payments.index)
    return frame, state


__all__ = ["build_features", "build_features_frame", "load_population", "circular_mean_hour", "to_epoch"]
