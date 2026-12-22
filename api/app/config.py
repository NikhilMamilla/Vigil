"""Environment settings and the shared contract files."""

import json
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


def _contract(name: str) -> dict:
    return json.loads((REPO_ROOT / "contracts" / f"{name}.json").read_text(encoding="utf-8"))


FEATURES: list[str] = [f["name"] for f in _contract("features")["features"]]
REASONS: dict = _contract("reason_codes")
TIERS: dict = _contract("tiers")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="VIGIL_", env_file=REPO_ROOT / ".env", extra="ignore", protected_namespaces=()
    )

    db_url: str = "sqlite:///./vigil.db"
    allowed_origins: str = ""
    model_dir: str = "ml/artifacts"
    scorer: str = "ml"

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]
