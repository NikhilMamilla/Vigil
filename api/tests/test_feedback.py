"""Feedback rules. Tests that expect no candidate have a control that does create one."""

from datetime import timedelta
from uuid import uuid4

import pytest
from conftest import new_hold, payload
from sqlalchemy import select

from app.db import utcnow
from app.models import Payee, Payment, Report
from app.services import feedback
from app.services.state import distinct_reporters

NOW = utcnow()
PAYEE = "payee_new_1"


def score(client, body=None, **changes) -> str:
    response = client.post("/v1/score", json=body or new_hold(**changes))
    assert response.status_code == 200
    return response.json()["request_id"]


def send(client, request_id, outcome):
    response = client.post("/v1/feedback", json={"request_id": request_id, "outcome": outcome})
    return response.status_code, response.json()


def reports(session, kind) -> list[str]:
    session.expire_all()
    rows = session.scalars(select(Report).where(Report.payee_id == PAYEE, Report.kind == kind))
    return sorted(r.reporter_id for r in rows)


def cancel_as(client, session, payer, when=NOW) -> str:
    request_id = score(client, payer_id=payer)
    assert feedback.record(session, request_id, "cancelled", when) == "ok"
    return request_id


OK, REPEAT = (200, {"status": "ok"}), (200, {"status": "already_recorded"})


@pytest.mark.parametrize("outcome", ["cancelled", "continued", "reported"])
def test_repeat_is_idempotent(client, session, outcome):
    request_id = score(client)
    before = len(session.scalars(select(Payment)).all()), len(session.scalars(select(Report)).all())
    assert send(client, request_id, outcome) == OK
    session.expire_all()
    after = len(session.scalars(select(Payment)).all()), len(session.scalars(select(Report)).all())
    assert sum(after) == sum(before) + 1
    assert send(client, request_id, outcome) == REPEAT
    session.expire_all()
    assert (len(session.scalars(select(Payment)).all()), len(session.scalars(select(Report)).all())) == after


@pytest.mark.parametrize(("first", "second"), [("cancelled", "continued"), ("continued", "cancelled")])
def test_conflicting_decision_is_409(client, first, second):
    request_id = score(client)
    assert send(client, request_id, first) == OK
    status, body = send(client, request_id, second)
    assert status == 409 and "detail" in body
    assert send(client, request_id, first) == REPEAT


def test_unknown_request_is_404(client):
    status, body = send(client, str(uuid4()), "cancelled")
    assert status == 404 and "detail" in body


def test_continued_completes_the_payment(client, session):
    request_id = score(client, payload(payee_id=PAYEE))
    send(client, request_id, "continued")
    paid = session.scalars(select(Payment).where(Payment.payee_id == PAYEE)).one()
    assert (paid.payer_id, paid.amount_inr, paid.status) == ("payer_demo_1", 700, "completed")
    assert session.get(Payee, PAYEE).first_seen_ts == paid.ts


def test_continued_registers_an_unseen_payee(client, session):
    request_id = score(client, payload(payee_id="payee_never_seen"))
    assert session.get(Payee, "payee_never_seen") is None
    send(client, request_id, "continued")
    assert session.get(Payee, "payee_never_seen").first_seen_ts is not None


@pytest.mark.parametrize("decision", ["cancelled", "continued"])
@pytest.mark.parametrize("report_first", [True, False])
def test_reported_is_independent_of_the_decision(client, session, decision, report_first):
    request_id = score(client)
    order = ["reported", decision] if report_first else [decision, "reported"]
    assert [send(client, request_id, o) for o in order] == [OK, OK]
    assert reports(session, "explicit") == ["payer_demo_1"]
    assert reports(session, "candidate") == []


def test_cancel_alone_creates_a_candidate_and_a_report_removes_it(client, session):
    request_id = score(client)
    send(client, request_id, "cancelled")
    assert reports(session, "candidate") == ["payer_demo_1"]  # control
    send(client, request_id, "reported")
    assert reports(session, "candidate") == []
    assert reports(session, "explicit") == ["payer_demo_1"]


def test_report_then_cancel_creates_no_candidate(client, session):
    request_id = score(client)
    send(client, request_id, "reported")
    send(client, request_id, "cancelled")
    assert reports(session, "candidate") == []


def test_cancel_of_an_allowed_payment_creates_no_candidate(client, session):
    send(client, score(client, payload()), "cancelled")
    assert session.scalars(select(Report).where(Report.kind == "candidate")).all() == []


def test_three_distinct_payers_create_one_report(client, session):
    cancel_as(client, session, "a", NOW - timedelta(days=29))
    cancel_as(client, session, "b", NOW - timedelta(days=1))
    assert (reports(session, "explicit"), reports(session, "candidate")) == ([], ["a", "b"])
    cancel_as(client, session, "c")
    assert (reports(session, "explicit"), reports(session, "candidate")) == ([f"cand_{PAYEE}_1"], [])
    row = session.scalars(select(Report).where(Report.payee_id == PAYEE)).one()
    assert row.ts == NOW.replace(tzinfo=None)  # the time of the third cancellation


def test_the_same_payer_is_only_one_candidate(client, session):
    for payer in ("a", "a", "a", "b"):
        cancel_as(client, session, payer)
    assert (reports(session, "explicit"), reports(session, "candidate")) == ([], ["a", "b"])


def test_candidates_older_than_30_days_are_ignored(client, session):
    cancel_as(client, session, "a", NOW - timedelta(days=31))
    cancel_as(client, session, "b", NOW - timedelta(days=1))
    cancel_as(client, session, "c")
    assert reports(session, "explicit") == []
    cancel_as(client, session, "d")  # control: a third candidate inside the window converts
    assert reports(session, "explicit") == [f"cand_{PAYEE}_1"]


def test_consumed_candidates_are_not_reused(client, session):
    for payer in ("a", "b", "c", "d", "e"):
        cancel_as(client, session, payer)
    assert reports(session, "explicit") == [f"cand_{PAYEE}_1"]
    cancel_as(client, session, "f")
    assert reports(session, "explicit") == [f"cand_{PAYEE}_1", f"cand_{PAYEE}_2"]


def test_reports_30d_counts_distinct_reporter_ids(client, session):
    for payer in ("a", "a", "b"):
        feedback.record(session, score(client, payer_id=payer), "reported", NOW)
    for payer in ("c", "d", "e"):
        cancel_as(client, session, payer)
    assert distinct_reporters(session, PAYEE, NOW + timedelta(minutes=1)) == 3  # a, b, cand_..._1


def test_three_reports_make_the_payee_blocked(client):
    for payer in ("a", "b", "c"):
        send(client, score(client, payer_id=payer), "reported")
    later = (utcnow() + timedelta(minutes=1)).isoformat()
    body = client.post("/v1/score", json=payload(payee_id=PAYEE, timestamp=later)).json()
    assert body["tier"] == "block" and body["risk"] >= 0.90
