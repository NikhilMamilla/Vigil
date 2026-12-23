"""Shared contracts loaded from the repo's contracts/ directory (override with VIGIL_CONTRACTS_DIR)."""

import json
import os
from pathlib import Path

CONTRACTS_DIR = Path(os.environ.get("VIGIL_CONTRACTS_DIR", Path(__file__).resolve().parents[2] / "contracts"))


def _load(name: str) -> dict:
    path = CONTRACTS_DIR / f"{name}.json"
    if not path.is_file():
        raise FileNotFoundError(f"Contract file missing: {path}. Set VIGIL_CONTRACTS_DIR to the contracts/ directory.")
    return json.loads(path.read_text(encoding="utf-8"))


FEATURES: dict = _load("features")
REASON_CODES: dict = _load("reason_codes")
TIERS: dict = _load("tiers")

FEATURE_NAMES: list[str] = [f["name"] for f in FEATURES["features"]]  # order is part of the contract
REQUEST_TYPES = ("pay", "pull", "link", "qr")
