"""Generator tests at small scale (100 users x 20 days). All data is synthetic."""

import hashlib

import numpy as np
import pandas as pd
import pytest

from vigil_ml.generator.build import generate, reports_30d
from vigil_ml.generator.config import DAY, REASON_CODES, Config
from vigil_ml.generator.qa import epoch

CFG = Config(users=100, days=20, seed=42)


def table_hash(df: pd.DataFrame) -> str:
    return hashlib.sha256(pd.util.hash_pandas_object(df, index=False).to_numpy().tobytes()).hexdigest()


@pytest.fixture(scope="module")
def data():
    return generate(CFG)


@pytest.fixture(scope="module")
def pay(data):
    p = data["payments"].copy()
    p["ts"] = epoch(p["timestamp"])
    p["created"] = epoch(p["payee_created_ts"])
    return p


@pytest.fixture(scope="module")
def events(data):
    ev = data["report_events"]
    return ev.assign(event_ts=epoch(ev["event_ts"]))


def test_same_seed_identical_different_seed_differs(data):
    assert table_hash(generate(CFG)["payments"]) == table_hash(data["payments"])
    assert table_hash(generate(Config(users=100, days=20, seed=7))["payments"]) != table_hash(data["payments"])


def test_columns_and_dtypes(data):
    p = data["payments"]
    expected = {
        "payment_id": "object", "timestamp": "object", "payer_id": "object", "payee_id": "object",
        "amount_inr": "float64", "request_type": "object", "active_call": "bool", "call_minutes": "float64",
        "payee_created_ts": "object", "payee_reports_30d": "int64", "payee_risk_band": "int64",
        "payee_confirmed_scam": "bool", "label_fraud": "int64", "scenario": "object", "true_drivers": "object",
    }
    assert list(p.columns) == list(expected)
    assert {c: str(t) for c, t in p.dtypes.items()} == expected
    assert p["timestamp"].str.endswith("+05:30").all()
    assert p["timestamp"].is_monotonic_increasing
    assert p["payment_id"].is_unique
    assert set(p["request_type"]) <= {"pay", "pull", "link", "qr"}
    assert p["payee_risk_band"].between(0, 3).all()
    assert list(data["payees"].columns) == ["payee_id", "kind", "created_ts"]
    assert set(data["payees"]["kind"]) <= {"known_merchant", "person", "mule"}
    assert list(data["report_events"].columns) == ["payee_id", "reporter_id", "event_ts"]
    assert {"user_id", "persona"} <= set(data["users"].columns)
    assert data["users"]["user_id"].str.fullmatch(r"u_[0-9a-f]{8}").all()


def test_fraud_rate_near_target(data):
    rate = data["payments"]["label_fraud"].mean()
    assert abs(rate / CFG.scam_rate - 1) <= 0.4


def test_honest_payments_to_young_payees_exist(pay):
    honest = pay[pay["label_fraud"] == 0]
    assert ((honest["ts"] - honest["created"]) < 30 * DAY).mean() > 0.005


def test_scam_payments_to_old_payees_exist(pay):
    scam = pay[pay["label_fraud"] == 1]
    assert ((scam["ts"] - scam["created"]) > 30 * DAY).mean() > 0.15


def test_honest_band_never_3_and_confirmed_rare(pay):
    honest = pay[pay["label_fraud"] == 0]
    assert (honest["payee_risk_band"] < 3).all()
    assert honest["payee_confirmed_scam"].mean() <= 0.0002


def test_no_payment_before_payee_created(pay):
    assert (pay["ts"] >= pay["created"]).all()
    scam = pay[pay["label_fraud"] == 1]
    assert (scam["ts"] >= scam["created"]).all()


def test_reports_30d_point_in_time_and_distinct(pay, events):
    # Brute-force recount for every payment whose payee has any report.
    for row in pay[pay["payee_id"].isin(events["payee_id"])].itertuples():
        ev = events[events["payee_id"] == row.payee_id]
        window = ev[(ev["event_ts"] < row.ts) & (ev["event_ts"] >= row.ts - 30 * DAY)]
        assert row.payee_reports_30d == window["reporter_id"].nunique()
    assert events.duplicated(["payee_id", "reporter_id"]).any(), "repeat reports must exist"


def test_reports_30d_unit():
    t = 100 * DAY
    ev = pd.DataFrame({
        "payee_id": ["p1"] * 5,
        "reporter_id": ["a", "a", "b", "c", "d"],
        "event_ts": [t - DAY, t - 2 * DAY, t, t - 31 * DAY, t + 1],  # a twice, b at t, c too old, d after
    })
    assert reports_30d(np.array(["p1", "p2"]), np.array([t, t]), ev).tolist() == [1, 0]


def test_confirmed_scam_needs_third_distinct_report_or_band3(pay, events):
    conf = pay[pay["payee_confirmed_scam"] & (pay["payee_risk_band"] < 3)]
    for row in conf.itertuples():
        ev = events[(events["payee_id"] == row.payee_id) & (events["event_ts"] < row.ts)
                    & (events["event_ts"] >= row.ts - 30 * DAY)]
        assert ev["reporter_id"].nunique() >= 3
    should = (pay["payee_reports_30d"] >= 3) | (pay["payee_risk_band"] == 3)
    assert (pay["payee_confirmed_scam"] == should).all()


def test_honest_request_mix(data):
    p = data["payments"]
    mix = p.loc[p["label_fraud"] == 0, "request_type"].value_counts(normalize=True)
    for rq, target, tol in [("pay", 0.70, 0.03), ("qr", 0.26, 0.03), ("link", 0.025, 0.01), ("pull", 0.015, 0.01)]:
        assert abs(mix.get(rq, 0) - target) <= tol, (rq, mix.get(rq, 0))


def test_scam_true_drivers_valid(data):
    p = data["payments"]
    scam = p[p["label_fraud"] == 1]
    assert len(scam) > 0
    for s in scam["true_drivers"]:
        codes = s.split(",")
        assert s and set(codes) <= set(REASON_CODES)
    assert (p.loc[p["label_fraud"] == 0, "true_drivers"] == "").all()


def test_identifier_rules(data):
    p, ev = data["payments"], data["report_events"]
    assert (p["payer_id"].str.len() <= 64).all() and (p["payee_id"].str.len() <= 64).all()
    assert not p["payer_id"].str.startswith("cand_").any()
    assert (ev["reporter_id"].str.len() <= 64).all()
    assert not ev["reporter_id"].str.startswith("cand_").any()
    # distinct reporters are distinct strings: every reporter id maps to exactly one user
    assert set(ev["reporter_id"]) <= set(data["users"]["user_id"])


# ---- M2.1 data hardening ----

def _first_payment(p):
    return ~p.duplicated(["payer_id", "payee_id"])


def test_compromised_contacts_were_paid_twice_before(data, pay):
    p = pay.assign(first=_first_payment(pay).to_numpy())
    comp = p[(p["label_fraud"] == 1) & ~p["first"]]
    assert abs(len(comp) - round(CFG.compromised_contact_share * p["label_fraud"].sum())) <= 1
    assert set(comp["scenario"]) <= {"impersonation", "pull_trap"}
    kinds = data["payees"].set_index("payee_id")["kind"]
    assert (comp["payee_id"].map(kinds) == "person").all()
    assert comp["payee_id"].is_unique
    for row in comp.itertuples():
        earlier = p[(p["payer_id"] == row.payer_id) & (p["payee_id"] == row.payee_id) & (p["ts"] < row.ts)]
        assert len(earlier) >= 2 and (earlier["label_fraud"] == 0).all()


def test_honest_long_call_share(pay):
    calls = pay[(pay["label_fraud"] == 0) & pay["active_call"]]
    assert 0.20 <= (calls["call_minutes"] > 20).mean() <= 0.30


def test_scam_prior_report_share(pay, events):
    p = pay.assign(first=_first_payment(pay).to_numpy())
    rows = p[(p["label_fraud"] == 1) & p["first"] & p["scenario"].isin(["impersonation", "pull_trap"])]
    first_event = events.groupby("payee_id")["event_ts"].min()
    share = (rows["payee_id"].map(first_event) < rows["ts"]).mean()
    assert 0.15 <= share <= 0.55, share  # target 0.35 on a small sample


def test_honest_reports_share_and_never_three_reporters(data, events):
    p = data["payments"]
    scam_payees = set(p.loc[p["label_fraud"] == 1, "payee_id"])
    honest_persons = set(p.loc[p["label_fraud"] == 0, "payee_id"]) & set(
        data["payees"].loc[data["payees"]["kind"] == "person", "payee_id"]) - scam_payees
    ev = events[events["payee_id"].isin(honest_persons)]
    assert 0.008 <= ev["payee_id"].nunique() / len(honest_persons) <= 0.025
    assert ev.groupby("payee_id")["reporter_id"].nunique().max() <= 2


def test_first_time_payments_are_larger(pay):
    honest = pay[pay["label_fraud"] == 0]
    first = _first_payment(honest)
    big = honest["amount_inr"] >= 10_000
    assert big[first].mean() > big[~first].mean()


def test_late_joiners_pay_nothing_before_joining(data, pay):
    users = data["users"].set_index("user_id")
    assert (users["join_day"] > 0).mean() > 0.05
    assert users["join_day"].max() <= CFG.days - 10
    join_ts = CFG.start_epoch + pay["payer_id"].map(users["join_day"]).to_numpy() * DAY
    assert (pay["ts"] >= join_ts).all()


def test_high_value_impersonation_share():
    """About 25% of (non-compromised) impersonation scams draw 25,000 to 100,000 INR; nothing above 100,000."""
    p = generate(Config(users=600, days=30, seed=5))["payments"]
    p = p.sort_values("timestamp")
    p["first"] = ~p.duplicated(["payer_id", "payee_id"])
    imp = p[(p["scenario"] == "impersonation") & p["first"]]
    high = imp["amount_inr"].between(25_000, 100_000)
    assert len(imp) > 100
    assert 0.15 <= high.mean() <= 0.45, high.mean()
    assert imp["amount_inr"].max() <= 100_000
