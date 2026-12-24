"""python -m vigil_ml.train --data ml/data/raw --out ml/artifacts [--report ml/reports/model.md]

Trains the risk model on synthetic data and writes the serving artifacts, then evaluates once on test.
Splits by IST day: train 0-59, early stopping 60-66, calibration 67-74, test 75+.
  1. XGBoost on the 16 contract features with monotone constraints (MONOTONE); 12-config grid, early
     stopping on PR-AUC (days 60-66), the config with the best average precision on days 60-66 wins.
  2. Isotonic vs Platt calibration on days 67-74, chosen by mean Brier score over 2 payer-grouped folds.
"""

import argparse
import hashlib
import itertools
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss
from sklearn.model_selection import GroupKFold

from .contracts import FEATURE_NAMES
from .eval.metrics import pr_auc
from .eval.split import model_split_labels
from .features import build_features_frame
from .population import compute_population
from .scorer import MODEL_INPUTS, calibrate

SEED = 0
GRID = list(itertools.product((3, 4, 5), (0.05, 0.1), (1, 5)))  # max_depth, learning_rate, min_child_weight
MAX_ROUNDS, PATIENCE = 2000, 50
# Monotone constraints: +1 risk never falls as the feature rises, -1 never rises, 0 unconstrained.
INCREASING = ("log_amount", "amount_ratio_median", "amount_ratio_p90", "amount_over_10k", "is_first_payment_to_payee",
              "high_value_new_payee", "active_call", "call_minutes", "payee_reports_30d", "payee_risk_band",
              "hour_deviation", "req_pull", "req_link")
DECREASING = ("payee_age_days",)
MONOTONE = {f: 1 if f in INCREASING else -1 if f in DECREASING else 0 for f in FEATURE_NAMES}


def fit_xgb(x, y, x_val, y_val, depth, lr, mcw, names):
    params = {"objective": "binary:logistic", "eval_metric": "aucpr", "tree_method": "hist",
              "max_depth": depth, "eta": lr, "min_child_weight": mcw, "seed": SEED,
              "monotone_constraints": "(" + ",".join(str(MONOTONE[f]) for f in names) + ")"}
    dtrain, dval = xgb.DMatrix(x, y, feature_names=names), xgb.DMatrix(x_val, y_val, feature_names=names)
    booster = xgb.train(params, dtrain, MAX_ROUNDS, evals=[(dval, "early_stop")],
                        early_stopping_rounds=PATIENCE, verbose_eval=False)
    best = booster.best_iteration
    booster = booster[: best + 1]
    return booster, {"max_depth": depth, "learning_rate": lr, "min_child_weight": mcw, "rounds": best + 1,
                     "pr_auc": pr_auc(y_val, booster.predict(dval))}


def platt(margin, y):
    lr = LogisticRegression(C=1e6, max_iter=1000).fit(margin.reshape(-1, 1), y)
    return {"method": "sigmoid", "a": float(lr.coef_[0, 0]), "b": float(lr.intercept_[0])}


def isotonic(raw, y):
    iso = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip").fit(raw, y)
    return {"method": "isotonic", "x": iso.X_thresholds_.tolist(), "y": iso.y_thresholds_.tolist()}


def choose_calibration(raw, margin, y, groups) -> tuple[dict, dict]:
    briers = {"isotonic": [], "sigmoid": []}
    for fit_idx, ev_idx in GroupKFold(n_splits=2).split(raw, y, groups):
        for name, cal in (("isotonic", isotonic(raw[fit_idx], y[fit_idx])),
                          ("sigmoid", platt(margin[fit_idx], y[fit_idx]))):
            briers[name].append(brier_score_loss(y[ev_idx], calibrate(cal, raw[ev_idx], margin[ev_idx])))
    mean = {k: float(np.mean(v)) for k, v in briers.items()}
    chosen = min(mean, key=lambda k: (mean[k], k))
    cal = isotonic(raw, y) if chosen == "isotonic" else platt(margin, y)
    return cal, mean


def prepare(data: Path) -> dict:
    return prepare_frames(pd.read_parquet(data / "payments.parquet"),
                          pd.read_parquet(data / "users.parquet", columns=["user_id", "persona"]))


def prepare_frames(p: pd.DataFrame, users: pd.DataFrame) -> dict:
    pop = compute_population(p)
    feats, state = build_features_frame(p, population=pop, return_state=True)
    return {"payments": p, "users": users, "population": pop, "features": feats, "state": state,
            "split": model_split_labels(p["timestamp"]), "y": p["label_fraud"].to_numpy()}


def train(ctx: dict, out: Path, grid=GRID, log=print) -> dict:
    """Fits everything on ctx (from prepare) and writes the artifacts to out. Returns training details."""
    split, y = ctx["split"], ctx["y"]
    x16 = ctx["features"][FEATURE_NAMES].to_numpy(dtype=np.float64)
    tr, es, ca = split == "train", split == "early_stop", split == "calibration"

    results, best = [], None
    for depth, lr, mcw in grid:
        booster, r = fit_xgb(x16[tr], y[tr], x16[es], y[es], depth, lr, mcw, MODEL_INPUTS)
        results.append(r)
        log(f"  grid depth={depth} lr={lr} mcw={mcw}: rounds {r['rounds']}, PR-AUC days 60-66 {r['pr_auc']:.4f}")
        if best is None or r["pr_auc"] > best[1]["pr_auc"]:
            best = (booster, r)
    booster, chosen = best

    dm_ca = xgb.DMatrix(x16[ca], feature_names=MODEL_INPUTS)
    margin = booster.predict(dm_ca, output_margin=True)
    raw = 1 / (1 + np.exp(-margin))
    cal, briers = choose_calibration(raw, margin, y[ca], ctx["payments"]["payer_id"].to_numpy()[ca])
    log(f"  calibration Brier (2-fold, days 67-74): {briers} -> {cal['method']}")

    out.mkdir(parents=True, exist_ok=True)
    booster.save_model(str(out / "model.json"))
    (out / "calibrator.json").write_text(json.dumps(cal) + "\n", encoding="utf-8")
    (out / "population.json").write_text(json.dumps(ctx["population"], indent=2) + "\n", encoding="utf-8")
    version = "xgb-" + hashlib.sha256((out / "model.json").read_bytes()).hexdigest()[:10]
    meta = {
        "version": version, "source": "synthetic",
        "features": FEATURE_NAMES, "model_inputs": MODEL_INPUTS, "monotone_constraints": MONOTONE,
        "libraries": {"numpy": np.__version__, "xgboost": xgb.__version__},
        "splits": "IST day: train 0-59, early_stop 60-66, calibration 67-74, test 75+",
        "train_rows": int(tr.sum()), "train_scams": int(y[tr].sum()),
        "chosen": chosen, "calibration": {"method": cal["method"], "brier_2fold": briers},
        "metrics": {},
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return {"grid": results, "chosen": chosen, "briers": briers, "calibration": cal["method"], "version": version,
            "x16": x16}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m vigil_ml.train")
    ap.add_argument("--data", type=Path, default=Path("ml/data/raw"))
    ap.add_argument("--out", type=Path, default=Path("ml/artifacts"))
    ap.add_argument("--report", type=Path, default=Path("ml/reports/model.md"))
    a = ap.parse_args(argv)
    t0 = time.perf_counter()
    ctx = prepare(a.data)
    print(f"Training on synthetic data from {a.data}")
    info = train(ctx, a.out)
    train_s = time.perf_counter() - t0
    print(f"Artifacts written to {a.out} (version {info['version']}), training {train_s:.0f} s")

    from .eval.model_report import report

    text, metrics = report(ctx, info, a.out, train_s)
    meta_path = a.out / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["metrics"] = metrics
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    a.report.parent.mkdir(parents=True, exist_ok=True)
    a.report.write_text(text, encoding="utf-8")
    print(f"Report written to {a.report} (measured on synthetic data), total {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    main()
