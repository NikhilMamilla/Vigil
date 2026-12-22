"""The interface between the API and the model package (docs/ARCHITECTURE.md)."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.config import REPO_ROOT, Settings


@dataclass
class RuleResult:
    risk: float
    tier_floor: str | None
    rule_hits: list[str]
    forced_reasons: list[str]


class FeatureBuilder(Protocol):
    def __call__(self, payment: dict, user_state: dict, payee_state: dict) -> dict: ...


class RuleEngine(Protocol):
    def __call__(self, features: dict, payee_state: dict, risk: float) -> RuleResult: ...


class Scorer(Protocol):
    def score(self, features: dict) -> tuple[float, list[dict]]: ...


@dataclass
class Engine:
    name: str  # "ml" or "stub"
    version: str
    build_features: FeatureBuilder
    apply_rules: RuleEngine
    scorer: Scorer


def load_engine(settings: Settings) -> Engine:
    if settings.scorer == "stub":
        from app.scoring import stub

        return Engine("stub", "stub", stub.build_features, stub.apply_rules, stub.StubScorer())
    if settings.scorer != "ml":
        raise RuntimeError(f"VIGIL_SCORER must be 'ml' or 'stub', not {settings.scorer!r}")

    model_dir = Path(settings.model_dir)
    if not model_dir.is_absolute():
        model_dir = REPO_ROOT / model_dir
    hint = "Set VIGIL_SCORER=stub to run with the STUB scorer."
    try:
        from vigil_ml import features, rules, scorer
    except ImportError as exc:
        raise RuntimeError(f"VIGIL_SCORER=ml but vigil_ml cannot be imported: {exc}. {hint}") from exc
    if not (model_dir / "population.json").is_file():
        raise RuntimeError(f"Model artifacts missing: no population.json in {model_dir}. {hint}")
    os.environ["VIGIL_MODEL_DIR"] = str(model_dir)  # vigil_ml reads population.json from here
    try:
        model = scorer.Scorer.load(str(model_dir))
    except Exception as exc:
        raise RuntimeError(f"Could not load model artifacts from {model_dir}: {exc}. {hint}") from exc
    version = str(getattr(model, "version", "unknown"))
    return Engine("ml", version, features.build_features, rules.apply_rules, model)
