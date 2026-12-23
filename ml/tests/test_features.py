import math
import statistics
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest

from vigil_ml import features
from vigil_ml.contracts import FEATURE_NAMES
from vigil_ml.features import build_features, build_features_frame

from conftest import POP

IST = timezone(timedelta(hours=5, minutes=30))
T = datetime(2026, 12, 22, 21, 15, tzinfo=IST)
PAYMENT = {"payer_id": "u_1", "payee_id": "p_1", "amount_inr": 2500.0, "request_type": "pay",
           "timestamp": T, "active_call": False, "call_minutes": 0.0}
RICH = {"n_payments": 30, "median_amount": 500.0, "p90_amount": 2000.0, "usual_hour": 20.0,
        "payments_last_hour": 1, "has_paid_payee": True}
PAYEE = {"first_seen_ts": T - timedelta(days=10), "reports_30d": 0, "risk_band": 0, "confirmed_scam": False}


def test_feature_names_match_contract():
    assert FEATURE_NAMES == [
        "payee_age_days", "is_first_payment_to_payee", "req_pull", "req_link", "req_qr", "payee_reports_30d",
        "payee_risk_band", "log_amount", "amount_ratio_median", "amount_ratio_p90", "amount_over_10k",
        "hour_deviation", "payments_last_hour", "active_call", "call_minutes", "high_value_new_payee",
    ]
    assert list(build_features(PAYMENT, RICH, PAYEE)) == FEATURE_NAMES


def test_rich_history_values():
    f = build_features(PAYMENT, RICH, PAYEE)
    assert f["amount_ratio_median"] == 5.0 and f["amount_ratio_p90"] == 1.25
    assert f["payee_age_days"] == pytest.approx(10.0)
    assert f["hour_deviation"] == pytest.approx(1.25)
    assert f["is_first_payment_to_payee"] == 0 and f["log_amount"] == pytest.approx(math.log1p(2500))


def test_none_user_state_uses_population(population_dir):
    state = {k: None for k in RICH}
    f = build_features(PAYMENT, state, PAYEE)
    assert f["amount_ratio_median"] == 2500 / POP["median_amount"]
    assert f["amount_ratio_p90"] == 2500 / POP["p90_amount"]
    assert f["payments_last_hour"] == 0 and f["is_first_payment_to_payee"] == 1


def test_fewer_than_5_payments_uses_population(population_dir):
    f = build_features(PAYMENT, {**RICH, "n_payments": 4}, PAYEE)
    assert f["amount_ratio_median"] == 2500 / POP["median_amount"]


def test_single_none_value_falls_back(population_dir):
    f = build_features(PAYMENT, {**RICH, "median_amount": None}, PAYEE)
    assert f["amount_ratio_median"] == 2500 / POP["median_amount"] and f["amount_ratio_p90"] == 1.25


def test_timezone_conversion_to_ist():
    utc = datetime(2026, 12, 22, 18, 30, tzinfo=timezone.utc)  # 00:00 IST next day
    f = build_features({**PAYMENT, "timestamp": utc}, {**RICH, "usual_hour": 23.0}, {**PAYEE, "first_seen_ts": None})
    assert f["hour_deviation"] == pytest.approx(1.0)


def test_hour_wraparound():
    ts = datetime(2026, 12, 22, 23, 0, tzinfo=IST)
    f = build_features({**PAYMENT, "timestamp": ts}, {**RICH, "usual_hour": 1.0}, PAYEE)
    assert f["hour_deviation"] == pytest.approx(2.0)


def test_first_seen_none_is_brand_new_and_future_is_clamped():
    assert build_features(PAYMENT, RICH, {**PAYEE, "first_seen_ts": None})["payee_age_days"] == 0.0
    assert build_features(PAYMENT, RICH, {**PAYEE, "first_seen_ts": T + timedelta(days=1)})["payee_age_days"] == 0.0


def test_missing_population_file_raises(tmp_path, monkeypatch):
    monkeypatch.setenv("VIGIL_MODEL_DIR", str(tmp_path))
    features._read_population.cache_clear()
    with pytest.raises(FileNotFoundError, match="population.json"):
        build_features(PAYMENT, {k: None for k in RICH}, PAYEE)


def test_unknown_request_type_and_naive_timestamp_rejected(small):
    with pytest.raises(ValueError, match="request_type"):
        build_features({**PAYMENT, "request_type": "collect"}, RICH, PAYEE)
    with pytest.raises(ValueError, match="timezone"):
        build_features({**PAYMENT, "timestamp": T.replace(tzinfo=None)}, RICH, PAYEE)
    bad = small["payments"].head(5).copy()
    bad.loc[bad.index[0], "request_type"] = "collect"
    with pytest.raises(ValueError, match="request_type"):
        build_features_frame(bad, population=POP)


def test_high_value_new_payee():
    f = build_features({**PAYMENT, "amount_inr": 10000.0}, {**RICH, "has_paid_payee": False}, PAYEE)
    assert f["amount_over_10k"] == 1 and f["high_value_new_payee"] == 1


# ---- parity: row-by-row serving path vs vectorised training path ----

def _percentile_90(ordered):
    position = 0.9 * (len(ordered) - 1)
    low = math.floor(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def _naive_states(p: pd.DataFrame, i: int):
    """user_state and payee_state computed the way the API computes them, from earlier rows only."""
    row = p.loc[i]
    t = datetime.fromisoformat(row["timestamp"])
    hist = p[(p["payer_id"] == row["payer_id"]) & (p["dt"] < t)].sort_values("dt", ascending=False)
    recent = hist.head(30)
    amounts = sorted(recent["amount_inr"])
    hours = [d.hour + d.minute / 60 for d in recent["dt"]]
    usual = None
    if hours:
        a = [h * math.tau / 24 for h in hours]
        usual = (math.atan2(sum(map(math.sin, a)), sum(map(math.cos, a))) * 24 / math.tau) % 24
    user = {
        "n_payments": len(recent),
        "median_amount": statistics.median(amounts) if amounts else None,
        "p90_amount": _percentile_90(amounts) if amounts else None,
        "usual_hour": usual,
        "payments_last_hour": int((hist["dt"] > t - timedelta(hours=1)).sum()),
        "has_paid_payee": bool((hist["payee_id"] == row["payee_id"]).any()),
    }
    payee = {"first_seen_ts": datetime.fromisoformat(row["payee_created_ts"]), "reports_30d": int(row["payee_reports_30d"]),
             "risk_band": int(row["payee_risk_band"]), "confirmed_scam": bool(row["payee_confirmed_scam"])}
    payment = {"payer_id": row["payer_id"], "payee_id": row["payee_id"], "amount_inr": float(row["amount_inr"]),
               "request_type": row["request_type"], "timestamp": t, "active_call": bool(row["active_call"]),
               "call_minutes": float(row["call_minutes"])}
    return payment, user, payee


def test_parity_row_by_row_vs_frame(small, population_dir):
    p = small["payments"].copy()
    frame = build_features_frame(p, population=POP)
    p["dt"] = p["timestamp"].map(datetime.fromisoformat)
    sample = np.random.default_rng(0).choice(len(p), size=500, replace=False)
    worst = 0.0
    for i in sample:
        row = build_features(*_naive_states(p, i))
        for name in FEATURE_NAMES:
            diff = abs(row[name] - frame.at[i, name])
            worst = max(worst, diff)
            assert diff <= 1e-9, (i, name, row[name], frame.at[i, name])
    print(f"parity: 500 rows x 16 features, max abs difference {worst:.3e}")


def test_leakage_labels_do_not_change_features(small):
    p = small["payments"]
    base = build_features_frame(p, population=POP)
    shuffled = p.copy()
    rng = np.random.default_rng(1)
    for col in ("label_fraud", "scenario", "true_drivers", "payee_confirmed_scam"):
        shuffled[col] = rng.permutation(shuffled[col].to_numpy())
    dropped = p.drop(columns=["label_fraud", "scenario", "true_drivers", "payee_confirmed_scam"])
    pd.testing.assert_frame_equal(base, build_features_frame(shuffled, population=POP))
    pd.testing.assert_frame_equal(base, build_features_frame(dropped, population=POP))


def test_frame_is_point_in_time(small):
    """Features of earlier payments do not change when later payments are removed."""
    p = small["payments"]
    cut = len(p) // 2
    full = build_features_frame(p, population=POP).iloc[:cut]
    pd.testing.assert_frame_equal(full, build_features_frame(p.iloc[:cut], population=POP))
