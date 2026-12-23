import json

import pytest

from vigil_ml import features
from vigil_ml.generator.build import generate
from vigil_ml.generator.config import Config

POP = {"median_amount": 800.0, "p90_amount": 4000.0, "usual_hour": 13.0}


@pytest.fixture(scope="session")
def small():
    """100 users x 20 days of synthetic data."""
    return generate(Config(users=100, days=20, seed=42))


@pytest.fixture
def population_dir(tmp_path, monkeypatch):
    (tmp_path / "population.json").write_text(json.dumps(POP), encoding="utf-8")
    monkeypatch.setenv("VIGIL_MODEL_DIR", str(tmp_path))
    features._read_population.cache_clear()
    yield tmp_path
    features._read_population.cache_clear()
