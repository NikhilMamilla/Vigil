import pytest
from conftest import new_hold, payload, today_at

from app.config import Settings
from app.models import Score
from app.scoring.engine import load_engine
from app.scoring.stub import apply_rules


def test_health_reports_the_stub(client):
    assert client.get("/v1/health").json() == {"status": "ok", "model_version": "stub", "scorer": "stub"}


def test_honest_repeat_payment_is_allowed(client, session):
    body = client.post("/v1/score", json=payload()).json()
    assert body["tier"] == "allow"
    assert (body["hold_seconds"], body["reasons"], body["safe_action"]) == (0, [], "proceed")
    assert set(body) == {"request_id", "risk", "tier", "hold_seconds", "reasons", "safe_action", "latency_ms"}
    row = session.get(Score, body["request_id"])
    assert (row.payee_id, row.tier, row.decision, row.reported) == ("payee_grocer_1", "allow", None, False)


@pytest.mark.parametrize("payer", [f"payer_demo_{i}" for i in range(1, 7)])
def test_every_persona_can_pay_their_known_payee(client, payer):
    persona = next(p for p in client.get("/v1/demo/personas").json()["personas"] if p["payer_id"] == payer)
    hour = {"1": 19, "2": 13, "3": 11, "4": 10, "5": 21, "6": 17}[payer[-1]]
    known = persona["payees"][0]["payee_id"]
    body = client.post("/v1/score", json=payload(payer_id=payer, payee_id=known, amount_inr=100,
                                                 timestamp=today_at(hour))).json()
    assert body["tier"] == "allow"


def test_large_pull_from_new_payee_is_held(client):
    body = client.post("/v1/score", json=new_hold()).json()
    assert body["tier"] == "hold"
    assert body["risk"] >= 0.60
    assert (body["hold_seconds"], body["safe_action"]) == (60, "cancel")
    assert [r["code"] for r in body["reasons"]] == ["R02", "R01", "R10"]


def test_large_first_payment_on_a_call_is_held(client):
    body = client.post("/v1/score", json=new_hold(request_type="pay", active_call=True, call_minutes=0)).json()
    assert (body["tier"], body["risk"] >= 0.60) == ("hold", True)
    assert [r["code"] for r in body["reasons"]] == ["R05", "R01", "R10"]


@pytest.mark.parametrize("off", [None, "active_call", "is_first_payment_to_payee", "amount_over_10k"])
def test_stub_call_rule_needs_all_three_conditions(off):
    on = {"active_call": 1, "is_first_payment_to_payee": 1, "amount_over_10k": 1, "req_pull": 0, "req_link": 0}
    result = apply_rules(on | ({off: 0} if off else {}), {"confirmed_scam": False}, 0.0)
    expected = ([], 0.0, None) if off else (["R_FLOOR_CALL_NEW_HIGH"], 0.60, "hold")
    assert (result.rule_hits, result.risk, result.tier_floor) == expected


def test_mule_payee_is_blocked_with_risk_at_least_090(client):
    body = client.post("/v1/score", json=payload(payee_id="payee_mule_1", amount_inr=100)).json()
    assert body["tier"] == "block"
    assert body["risk"] >= 0.90
    assert (body["hold_seconds"], body["safe_action"]) == (0, "call_bank")
    assert [r["code"] for r in body["reasons"]] == ["R04", "R08", "R01"]


@pytest.mark.parametrize(("lang", "first"), [
    ("hi", "यह अनुरोध आपसे पैसे मांगता है; इससे आपके खाते में पैसे नहीं आएंगे।"),
    ("te", "ఈ అభ్యర్థన మీ నుండి డబ్బు అడుగుతోంది; మీకు డబ్బు రాదు."),
])
def test_reasons_are_in_the_requested_language(client, lang, first):
    english = client.post("/v1/score", json=new_hold()).json()["reasons"]
    reasons = client.post("/v1/score", json=new_hold(lang=lang)).json()["reasons"]
    assert [r["code"] for r in reasons] == [r["code"] for r in english]
    assert reasons[0]["text"] == first
    assert not {r["text"] for r in reasons} & {r["text"] for r in english}


def test_ml_scorer_fails_loudly_when_unavailable(tmp_path):
    with pytest.raises(RuntimeError, match="VIGIL_SCORER=stub"):
        load_engine(Settings(_env_file=None, scorer="ml", model_dir=str(tmp_path)))
    with pytest.raises(RuntimeError, match="must be"):
        load_engine(Settings(_env_file=None, scorer="other"))


def test_ml_is_the_default_scorer(monkeypatch):
    monkeypatch.delenv("VIGIL_SCORER", raising=False)
    assert Settings(_env_file=None).scorer == "ml"


def test_cors_allows_only_configured_origins(client):
    for origin, allowed in [("http://localhost:5173", True), ("http://evil.example", False)]:
        headers = client.get("/v1/health", headers={"Origin": origin}).headers
        assert ("access-control-allow-origin" in headers) is allowed
