import pytest
from conftest import payload, today_at


@pytest.mark.parametrize("changes", [
    {"amount_inr": 0},
    {"amount_inr": -5},
    {"amount_inr": "700"},
    {"request_type": "transfer"},
    {"timestamp": "2026-12-22T21:15:00"},  # no offset
    {"timestamp": 1766400000},
    {"timestamp": "0001-01-01T00:00:00+05:30"},
    {"active_call": "yes"},
    {"call_minutes": -1},
    {"lang": "fr"},
    {"payer_id": ""},
    {"payer_id": "cand_payee_new_1_1"},
])
def test_invalid_values_are_rejected(client, changes):
    response = client.post("/v1/score", json=payload(**changes))
    assert response.status_code == 422
    assert "detail" in response.json()


@pytest.mark.parametrize("field", ["pin", "otp", "card", "account", "note"])
def test_unknown_and_sensitive_fields_are_rejected_and_not_echoed(client, field):
    assert client.post("/v1/score", json=payload()).status_code == 200
    response = client.post("/v1/score", json=payload(**{field: "secret-9137"}))
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == field
    assert "secret-9137" not in response.text


def test_missing_field_and_malformed_json(client):
    body = payload()
    del body["active_call"]
    assert client.post("/v1/score", json=body).status_code == 422
    assert client.post("/v1/score", content="{oops").status_code == 422


def test_call_minutes_and_lang_are_optional(client):
    assert client.post("/v1/score", json=payload(timestamp=today_at(19))).status_code == 200


def test_feedback_validation(client):
    good_id = "3f2b9c1e-7a4d-4c0b-9d55-1f6a2e8b4c10"
    for body in ({"request_id": "nope", "outcome": "cancelled"},
                 {"request_id": good_id, "outcome": "paused"},
                 {"request_id": good_id, "outcome": "cancelled", "otp": "1"}):
        assert client.post("/v1/feedback", json=body).status_code == 422
