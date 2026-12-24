"""Serving scorer loaded by the API: Scorer.load(dir).score(features) -> (risk, drivers).

risk: calibrated probability of fraud in [0, 1], before rules (the API applies rules after).
drivers: XGBoost's exact TreeSHAP contributions (pred_contribs, log-odds units), positive only,
largest first, as [{"feature", "contribution"}]. The Isolation Forest's anomaly_score is an extra
model input and can appear as a driver; the API maps it to R03 (contracts/reason_codes.json).

Artifacts are trusted files from this repository: isolation_forest.joblib is a pickle, so never point
the loader at a directory you do not control.
"""

import json
from pathlib import Path

import joblib
import numpy as np
import xgboost as xgb

from .contracts import FEATURE_NAMES

ANOMALY_INPUTS = ["log_amount", "amount_ratio_median", "hour_deviation", "payments_last_hour"]
MODEL_INPUTS = [*FEATURE_NAMES, "anomaly_score"]
ARTIFACTS = ("model.json", "isolation_forest.joblib", "calibrator.json", "population.json", "meta.json")


def anomaly_score(iso, x: np.ndarray) -> np.ndarray:
    """Higher means more anomalous (negated score_samples)."""
    return -iso.score_samples(np.asarray(x, dtype=np.float64))


def calibrate(cal: dict, raw: np.ndarray, margin: np.ndarray) -> np.ndarray:
    if cal["method"] == "isotonic":
        return np.interp(raw, cal["x"], cal["y"])  # clips outside the fitted range, like sklearn
    if cal["method"] == "sigmoid":
        return 1 / (1 + np.exp(-(cal["a"] * margin + cal["b"])))
    raise ValueError(f"Unknown calibration method {cal['method']!r}")


class Scorer:
    def __init__(self, booster: xgb.Booster, iso, calibrator: dict, meta: dict):
        self.booster, self.iso, self.calibrator, self.meta = booster, iso, calibrator, meta
        self.version: str = str(meta["version"])

    @classmethod
    def load(cls, model_dir: str) -> "Scorer":
        d = Path(model_dir)
        for name in ARTIFACTS:
            if not (d / name).is_file():
                raise FileNotFoundError(f"Model artifact missing: {d / name}")
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        if meta.get("model_inputs") != MODEL_INPUTS:
            raise ValueError(f"meta.json model_inputs do not match the contract feature order: {d / 'meta.json'}")
        booster = xgb.Booster()
        booster.load_model(str(d / "model.json"))
        calibrator = json.loads((d / "calibrator.json").read_text(encoding="utf-8"))
        return cls(booster, joblib.load(d / "isolation_forest.joblib"), calibrator, meta)

    def model_matrix(self, rows: np.ndarray) -> np.ndarray:
        """16 contract features (in order) -> 17 model inputs with anomaly_score appended."""
        idx = [FEATURE_NAMES.index(f) for f in ANOMALY_INPUTS]
        return np.column_stack([rows, anomaly_score(self.iso, rows[:, idx])])

    def contributions(self, rows: np.ndarray) -> np.ndarray:
        """TreeSHAP contributions, one column per model input plus the bias as the last column."""
        dm = xgb.DMatrix(self.model_matrix(rows), feature_names=MODEL_INPUTS)
        return self.booster.predict(dm, pred_contribs=True)

    def risk_from_contributions(self, contribs: np.ndarray) -> np.ndarray:
        margin = contribs.sum(axis=1)
        return np.clip(calibrate(self.calibrator, 1 / (1 + np.exp(-margin)), margin), 0.0, 1.0)

    def score(self, features: dict) -> tuple[float, list[dict]]:
        row = np.array([[float(features[f]) for f in FEATURE_NAMES]])
        contribs = self.contributions(row)
        risk = float(self.risk_from_contributions(contribs)[0])
        drivers = [{"feature": f, "contribution": float(c)} for f, c in zip(MODEL_INPUTS, contribs[0, :-1]) if c > 0]
        return risk, sorted(drivers, key=lambda d: -d["contribution"])
