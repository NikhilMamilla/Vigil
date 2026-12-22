from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db import IST
from app.main import create_app


@pytest.fixture
def client(tmp_path):
    settings = Settings(_env_file=None, scorer="stub", db_url=f"sqlite:///{tmp_path / 'test.db'}",
                        allowed_origins="http://localhost:5173")
    with TestClient(create_app(settings)) as c:
        yield c


@pytest.fixture
def session(client):
    with client.app.state.sessions() as s:
        yield s


def today_at(hour: int, minute: int = 0, days: int = 0) -> str:
    """Today (IST) at a clock time, plus an optional day offset."""
    day = datetime.now(IST) + timedelta(days=days)
    return day.replace(hour=hour, minute=minute, second=0, microsecond=0).isoformat()


def payload(**changes) -> dict:
    """An honest repeat payment by the salaried persona, at the usual hour."""
    return {
        "payer_id": "payer_demo_1", "payee_id": "payee_grocer_1", "amount_inr": 700,
        "request_type": "pay", "timestamp": today_at(19), "active_call": False, **changes,
    }


def new_hold(**changes) -> dict:
    """A pull request to a new payee above 10,000: always held by the rule."""
    return payload(**{"payee_id": "payee_new_1", "amount_inr": 25000, "request_type": "pull", **changes})
