import json
import shutil

import numpy as np
import pandas as pd
import pytest

from vigil_ml.contracts import CONTRACTS_DIR, FEATURE_NAMES
from vigil_ml.eval.metrics import recall_at_fpr
from vigil_ml.eval.split import model_split_labels
from vigil_ml.generator.build import generate
from vigil_ml.generator.config import Config
from vigil_ml.scorer import ARTIFACTS, MODEL_INPUTS, Scorer, calibrate
from vigil_ml.train import prepare_frames, train

GRID = [(3, 0.1, 1)]


@pytest.fixture(scope="session")
def ctx():
    """150 users x 90 days, so every model split (train, early stop, calibration, test) has data."""
    d = generate(Config(users=150, days=90, seed=3))
    return prepare_frames(d["payments"], d["users"][["user_id", "persona"]])


@pytest.fixture(scope="session")
def model_dir(ctx, tmp_path_factory):
    out = tmp_path_factory.mktemp("artifacts")
    train(ctx, out, grid=GRID, log=lambda *_: None)
    return out


def test_load_and_score(ctx, model_dir):
    scorer = Scorer.load(str(model_dir))
    assert isinstance(scorer.version, str) and scorer.version.startswith("xgb-")
    for f in ctx["features"].sample(200, random_state=0).to_dict("records"):
        risk, drivers = scorer.score(f)
        assert 0.0 <= risk <= 1.0
        contribs = [d["contribution"] for d in drivers]
        assert contribs == sorted(contribs, reverse=True) and all(c > 0 for c in contribs)
        assert {d["feature"] for d in drivers} <= set(MODEL_INPUTS)


def test_retraining_is_deterministic(ctx, model_dir, tmp_path):
    train(ctx, tmp_path, grid=GRID, log=lambda *_: None)
    rows = ctx["features"][FEATURE_NAMES].to_numpy(dtype=np.float64)[:5000]
    a, b = Scorer.load(str(model_dir)), Scorer.load(str(tmp_path))
    ra, rb = a.risk_from_contributions(a.contributions(rows)), b.risk_from_contributions(b.contributions(rows))
    assert np.max(np.abs(ra - rb)) <= 1e-6
    assert a.version == b.version


@pytest.mark.parametrize("name", ARTIFACTS)
def test_missing_artifact_raises_naming_file(model_dir, tmp_path, name):
    shutil.copytree(model_dir, tmp_path / "m")
    (tmp_path / "m" / name).unlink()
    with pytest.raises(FileNotFoundError, match=name.replace(".", r"\.")):
        Scorer.load(str(tmp_path / "m"))


def test_feature_order_matches_contract(model_dir):
    contract = [f["name"] for f in json.loads((CONTRACTS_DIR / "features.json").read_text(encoding="utf-8"))["features"]]
    meta = json.loads((model_dir / "meta.json").read_text(encoding="utf-8"))
    assert MODEL_INPUTS[:16] == FEATURE_NAMES == contract == meta["features"]
    assert meta["model_inputs"] == contract + ["anomaly_score"]


def test_wrong_feature_order_in_meta_is_rejected(model_dir, tmp_path):
    shutil.copytree(model_dir, tmp_path / "m")
    meta_path = tmp_path / "m" / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["model_inputs"] = meta["model_inputs"][::-1]
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(ValueError, match="feature order"):
        Scorer.load(str(tmp_path / "m"))


def test_calibrators():
    raw, margin = np.array([0.0, 0.25, 0.9, 1.0]), np.array([-3.0, 0.0, 3.0, 5.0])
    iso = calibrate({"method": "isotonic", "x": [0.1, 0.5], "y": [0.0, 0.4]}, raw, margin)
    assert iso.tolist() == pytest.approx([0.0, 0.15, 0.4, 0.4])  # clipped outside the fitted range
    sig = calibrate({"method": "sigmoid", "a": 1.0, "b": 0.0}, raw, margin)
    assert sig[1] == pytest.approx(0.5) and np.all(np.diff(sig) > 0)


def test_model_split_days():
    days = pd.Series([f"2026-09-{d:02d}T10:00:00+05:30" for d in (1, 30)] +
                     [f"2026-10-{d:02d}T10:00:00+05:30" for d in (30, 31)] +
                     [f"2026-11-{d:02d}T10:00:00+05:30" for d in (6, 7, 14, 15)])
    # day index: 0, 29, 59, 60, 66, 67, 74, 75
    assert model_split_labels(days).tolist() == ["train", "train", "train", "early_stop", "early_stop",
                                                  "calibration", "calibration", "test"]


def test_recall_at_fpr():
    y = np.array([1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1])
    s = np.array([10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0], dtype=float)
    assert recall_at_fpr(y, s, 0.0) == pytest.approx(1 / 3)  # stop before the first honest payment
    assert recall_at_fpr(y, s, 0.125) == pytest.approx(2 / 3)  # one of 8 honest flagged
