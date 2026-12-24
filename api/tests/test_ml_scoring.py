"""The committed model served through the API. Scores are from a model trained on synthetic data."""

import json
import shutil

import pytest
from conftest import new_hold, payload, today_at
from fastapi.testclient import TestClient

from app.config import REPO_ROOT, Settings
from app.main import create_app

ARTIFACTS = REPO_ROOT / "ml" / "artifacts"


def ml_settings(db_dir, model_dir="ml/artifacts") -> Settings:
    return Settings(_env_file=None, scorer="ml", model_dir=str(model_dir), db_url=f"sqlite:///{db_dir / 'ml.db'}")


@pytest.fixture(scope="module")
def ml_client(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("VIGIL_MODEL_DIR", "")  # load_engine sets it; restore it afterwards
        with TestClient(create_app(ml_settings(tmp_path_factory.mktemp("ml")))) as client:
            yield client


def score(client, body: dict) -> tuple:
    response = client.post("/v1/score", json=body)
    assert response.status_code == 200, response.text
    result = response.json()
    return result["tier"], result["risk"], [r["code"] for r in result["reasons"]]


def test_health_shows_the_model_version(ml_client):
    version = json.loads((ARTIFACTS / "meta.json").read_text(encoding="utf-8"))["version"]
    assert ml_client.get("/v1/health").json() == {"status": "ok", "model_version": version, "scorer": "ml"}


@pytest.mark.parametrize("payer", [f"payer_demo_{i}" for i in range(1, 7)])
def test_known_payee_is_allowed(ml_client, payer):
    personas = ml_client.get("/v1/demo/personas").json()["personas"]
    known = next(p for p in personas if p["payer_id"] == payer)["payees"][0]["payee_id"]
    hour = {"1": 19, "2": 13, "3": 11, "4": 10, "5": 21, "6": 17}[payer[-1]]
    body = payload(payer_id=payer, payee_id=known, amount_inr=100, timestamp=today_at(hour))
    tier, risk, reasons = score(ml_client, body)
    assert (tier, reasons) == ("allow", [])
    assert risk < 0.30


def test_large_pull_from_new_payee_is_held(ml_client):
    tier, risk, reasons = score(ml_client, new_hold())
    assert (tier, reasons) == ("hold", ["R02", "R01", "R10"])
    assert 0.60 <= risk <= 1


def test_large_first_payment_on_a_call_is_held(ml_client):
    body = new_hold(request_type="pay", amount_inr=49000, active_call=True, call_minutes=15)
    tier, risk, reasons = score(ml_client, body)
    assert (tier, reasons) == ("hold", ["R05", "R01", "R10"])
    assert 0.60 <= risk <= 1


def test_reported_payee_is_blocked(ml_client):
    tier, risk, reasons = score(ml_client, payload(payee_id="payee_mule_1", amount_inr=2000))
    assert (tier, reasons) == ("block", ["R04", "R08", "R01"])
    assert risk >= 0.90


def test_unknown_payer_uses_population_stats(ml_client):
    tier, risk, _ = score(ml_client, payload(payer_id="payer_unseen", payee_id="payee_unseen", amount_inr=200))
    assert tier in {"allow", "nudge", "hold"}
    assert 0 <= risk <= 1


@pytest.mark.parametrize("missing", ["model.json", "calibrator.json", "population.json", "meta.json"])
def test_startup_fails_naming_the_missing_file(tmp_path, monkeypatch, missing):
    monkeypatch.setenv("VIGIL_MODEL_DIR", "")  # load_engine may set it; restore it afterwards
    model_dir = tmp_path / "model"
    shutil.copytree(ARTIFACTS, model_dir)
    (model_dir / missing).unlink()
    with pytest.raises(RuntimeError, match=missing.replace(".", r"\.")):
        create_app(ml_settings(tmp_path, model_dir))


@pytest.mark.parametrize("huge", [{"amount_inr": 1e308}, {"amount_inr": 1e100}, {"active_call": True, "call_minutes": 1e308}])
def test_a_huge_but_valid_number_is_scored(ml_client, huge):
    # The contract sets no maximum, but the model reads 32-bit floats, where these are infinite.
    assert score(ml_client, new_hold(**huge))[0] == "hold"
