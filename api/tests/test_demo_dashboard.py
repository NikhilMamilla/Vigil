import re
from datetime import timedelta

from conftest import new_hold, payload
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import Settings
from app.db import to_db, utcnow
from app.main import create_app
from app.models import Base, Payment, Report
from app.services import seed

EMPTY = {"payments_scored": 0, "tiers": {"allow": 0, "nudge": 0, "hold": 0, "block": 0},
         "cancelled": 0, "continued": 0, "reported": 0, "avg_latency_ms": 0, "p95_latency_ms": 0}


def just_now(minutes=0) -> str:
    return (utcnow() - timedelta(minutes=minutes)).isoformat()


def dump(session) -> dict:
    session.expire_all()
    return {t.name: sorted(map(str, session.execute(select(t)))) for t in Base.metadata.sorted_tables}


def test_personas(client):
    personas = client.get("/v1/demo/personas").json()["personas"]
    assert len(personas) == 6
    for p in personas:
        assert set(p) == {"payer_id", "name", "payees"}
        assert [x["kind"] for x in p["payees"]] == ["honest", "new", "mule"]
        assert set(p["payees"][0]) == {"payee_id", "label", "kind"}


def test_missing_database_is_created_and_seeded_on_start(tmp_path):
    path = tmp_path / "fresh.db"
    settings = Settings(_env_file=None, scorer="stub", db_url=f"sqlite:///{path}")
    assert not path.exists()
    with TestClient(create_app(settings)) as fresh:
        assert len(fresh.get("/v1/demo/personas").json()["personas"]) == 6
        with fresh.app.state.sessions() as s:
            newest = s.scalars(select(Payment.ts).order_by(Payment.ts.desc())).first()
            assert to_db(utcnow() - timedelta(days=2)) < newest < to_db(utcnow())  # dates follow today
            assert s.scalars(select(Report.ts)).first() > to_db(utcnow() - timedelta(days=30))
        blocked = fresh.post("/v1/score", json=payload(payee_id="payee_mule_1")).json()
        assert blocked["tier"] == "block"
    with TestClient(create_app(settings)) as again:  # a restart that keeps the file keeps its data
        assert again.get("/v1/dashboard/summary?window_hours=48").json()["payments_scored"] == 1


def test_payee_labels_do_not_reveal_the_answer(client):
    labels = {p["payee_id"]: p["label"] for p in seed.load()["payees"]}
    assert labels["payee_mule_1"] == "Quick Refund Desk"
    banned = re.compile("mule|scam|fraud|report|risk|honest|suspicious", re.IGNORECASE)
    assert [label for label in labels.values() if banned.search(label)] == []


def test_reset_restores_exactly_the_seed(client, session):
    seeded = dump(session)
    assert len(seeded["payments"]) == 180
    request_id = client.post("/v1/score", json=new_hold()).json()["request_id"]
    client.post("/v1/feedback", json={"request_id": request_id, "outcome": "reported"})
    client.post("/v1/feedback", json={"request_id": request_id, "outcome": "continued"})
    assert dump(session) != seeded
    assert client.post("/v1/demo/reset").json() == {"status": "ok"}
    assert dump(session) == seeded


def test_summary_counts(client):
    assert client.get("/v1/dashboard/summary").json() == EMPTY
    ids = [client.post("/v1/score", json=body).json()["request_id"] for body in (
        payload(timestamp=just_now(), amount_inr=100),
        new_hold(timestamp=just_now()),
        payload(timestamp=just_now(), payee_id="payee_mule_1"),
        payload(timestamp=just_now(minutes=60 * 48)),  # outside the default window
    )]
    for request_id, outcome in [(ids[0], "continued"), (ids[1], "cancelled"), (ids[1], "reported")]:
        client.post("/v1/feedback", json={"request_id": request_id, "outcome": outcome})
    day = client.get("/v1/dashboard/summary").json()
    assert day["payments_scored"] == 3
    assert (day["tiers"]["hold"], day["tiers"]["block"], sum(day["tiers"].values())) == (1, 1, 3)
    assert (day["cancelled"], day["continued"], day["reported"]) == (1, 1, 1)
    assert client.get("/v1/dashboard/summary?window_hours=72").json()["payments_scored"] == 4
    assert client.get("/v1/dashboard/summary?window_hours=0").status_code == 422


def test_holds_list(client):
    client.post("/v1/score", json=payload())  # allowed, so not listed
    older = client.post("/v1/score", json=new_hold(timestamp=just_now(minutes=5))).json()["request_id"]
    newer = client.post("/v1/score", json=payload(payee_id="payee_mule_1", timestamp=just_now())).json()["request_id"]
    client.post("/v1/feedback", json={"request_id": older, "outcome": "cancelled"})
    items = client.get("/v1/dashboard/holds").json()["holds"]
    assert [i["request_id"] for i in items] == [newer, older]
    assert set(items[0]) == {"request_id", "timestamp", "payer_id", "payee_id", "amount_inr", "risk", "tier",
                             "reason_codes", "outcome", "reported"}
    assert (items[0]["tier"], items[0]["outcome"], items[0]["reported"]) == ("block", None, False)
    assert items[1]["outcome"] == "cancelled" and items[1]["reason_codes"][:2] == ["R02", "R01"]
    assert items[1]["timestamp"].endswith("+05:30")
    assert len(client.get("/v1/dashboard/holds?limit=1").json()["holds"]) == 1


def test_flagged_payees(client):
    mule = {"payee_id": "payee_mule_1", "reports_30d": 4, "risk_band": 2, "confirmed_scam": True}
    assert client.get("/v1/dashboard/payees/flagged").json() == {"payees": [mule]}
    request_id = client.post("/v1/score", json=new_hold(payee_id="payee_unseen")).json()["request_id"]
    client.post("/v1/feedback", json={"request_id": request_id, "outcome": "reported"})
    assert {"payee_id": "payee_unseen", "reports_30d": 1, "risk_band": 0, "confirmed_scam": False} \
        in client.get("/v1/dashboard/payees/flagged").json()["payees"]
