import json

import numpy as np
import pandas as pd
import pytest

from vigil_ml.eval.baselines import evaluate, render
from vigil_ml.eval.metrics import alert_flags, bootstrap_ci, honest_flagged_for_recall, pr_auc, recall_at
from vigil_ml.eval.reasons import reason_truth
from vigil_ml.eval.split import split_labels
from vigil_ml.features import build_features_frame
from vigil_ml.population import compute_population, main as population_main

from conftest import POP


def test_split_is_chronological():
    days = [0, 59, 60, 74, 75, 89]
    ts = pd.Series(["2026-09-01T00:00:00+05:30"] + [str(pd.Timestamp("2026-09-01") + pd.Timedelta(days=d))[:10] + "T23:59:59+05:30" for d in days])
    assert split_labels(ts).tolist() == ["train", "train", "train", "valid", "valid", "test", "test"]


def test_recall_and_alerts():
    y = np.array([1, 0, 0, 0, 1, 0, 0, 0, 0, 0])
    s = np.array([.9, .8, .1, .1, .2, .1, .1, .1, .1, .1])
    assert alert_flags(s, 0.2).sum() == 2
    assert recall_at(y, s, 0.2) == 0.5
    assert honest_flagged_for_recall(y, s, 0.5) == 0.0
    assert honest_flagged_for_recall(y, s, 1.0) == pytest.approx(1 / 8)  # .9 .8 .2: one honest above .2
    assert pr_auc(y, s) == pytest.approx((1 + 2 / 3) / 2)


def test_ties_are_deterministic():
    s = np.zeros(1000)
    assert (alert_flags(s, 0.01) == alert_flags(s, 0.01)).all()
    assert alert_flags(s, 0.01).sum() == 10


def test_bootstrap_ci_bounds():
    rng = np.random.default_rng(0)
    y = (rng.random(2000) < 0.05).astype(int)
    s = y * 0.5 + rng.random(2000)
    ci = bootstrap_ci(y, s, rng.integers(0, 100, 2000), n_boot=50)
    assert 0 < ci["pr_auc"][0] <= ci["pr_auc"][1] < 1
    assert 0 <= ci["recall_at_1pct"][0] <= ci["recall_at_1pct"][1] <= 1


def test_reason_truth():
    f = {"is_first_payment_to_payee": 1, "req_pull": 0, "req_link": 1, "req_qr": 0, "amount_ratio_median": 3.0,
         "payee_reports_30d": 0, "active_call": 0, "hour_deviation": 4.0, "payments_last_hour": 2,
         "payee_risk_band": 2, "high_value_new_payee": 0}
    assert reason_truth(f) == ["R01", "R03", "R06", "R08", "R09"]
    assert reason_truth({**f, "is_first_payment_to_payee": 0, "req_link": 0, "amount_ratio_median": 1,
                         "hour_deviation": 0, "payee_risk_band": 0}) == []


def test_population_uses_train_only(small, tmp_path):
    pop = compute_population(small["payments"])
    assert pop["meta"]["source"] == "synthetic" and pop["meta"]["rows"] == len(small["payments"])  # 20 days: all train
    assert 0 <= pop["usual_hour"] < 24 and pop["p90_amount"] > pop["median_amount"] > 0
    small["payments"].to_parquet(tmp_path / "payments.parquet")
    population_main(["--in", str(tmp_path), "--out", str(tmp_path / "a" / "population.json")])
    assert json.loads((tmp_path / "a" / "population.json").read_text())["median_amount"] == pop["median_amount"]


def test_evaluate_and_render_smoke(small):
    p = small["payments"]
    feats, state = build_features_frame(p, population=POP, return_state=True)
    df = pd.concat([p, state[["n_payments"]]], axis=1)
    df["persona"] = df["payer_id"].map(small["users"].set_index("user_id")["persona"])
    overall, rows = evaluate(df, feats["amount_ratio_median"].to_numpy(), ci=False)
    assert overall["scams"] == int(p["label_fraud"].sum()) and len(rows) >= 9
    md = render({"test": {"amount-only": (overall, rows)}}, {"test": (len(df), overall["scams"])}, 1.0)
    assert md.startswith("# Baselines (measured on synthetic data)")


def test_single_feature_table(small):
    from vigil_ml.eval.baselines import single_feature_table

    p = small["payments"]
    rows = single_feature_table(build_features_frame(p, population=POP), p["label_fraud"].to_numpy())
    assert len(rows) == 16 and {r["direction"] for r in rows} <= {"feature", "negative"}
    assert [r["pr_auc"] for r in rows] == sorted((r["pr_auc"] for r in rows), reverse=True)
