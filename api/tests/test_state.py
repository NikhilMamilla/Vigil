from datetime import datetime, timedelta

import pytest

from app.db import IST, to_db
from app.models import Payee, Payment, Report
from app.services import state

NOW = datetime(2026, 12, 20, 15, 0, tzinfo=IST)


def pay(session, minutes_ago, amount=100.0, payee="p", status="completed"):
    session.add(Payment(payer_id="u", payee_id=payee, amount_inr=amount, status=status, request_type="pay",
                        ts=to_db(NOW - timedelta(minutes=minutes_ago))))


def report(session, reporter, days_ago, kind="explicit"):
    session.add(Report(payee_id="p", reporter_id=reporter, kind=kind, ts=to_db(NOW - timedelta(days=days_ago))))


def test_usual_hour_wraps_midnight():
    assert state.circular_mean_hour([22, 1]) == pytest.approx(23.5)
    assert state.circular_mean_hour([10, 12]) == pytest.approx(11)
    assert state.circular_mean_hour([]) is None


def test_percentile_90():
    assert state.percentile_90([5]) == 5
    assert state.percentile_90(list(range(11))) == pytest.approx(9)


def test_user_state_uses_only_completed_payments_before_the_moment(session):
    for minutes, amount in [(30, 100), (59, 200), (61, 300)]:
        pay(session, minutes, amount)
    pay(session, -5, 9999)  # after the payment being scored
    pay(session, 10, 9999, status="failed")
    pay(session, 0, 9999)  # the same instant is not "before"
    s = state.user_state(session, "u", "p", NOW)
    assert (s["n_payments"], s["median_amount"], s["payments_last_hour"]) == (3, 200, 2)
    assert s["has_paid_payee"] is True
    assert state.user_state(session, "u", "other", NOW)["has_paid_payee"] is False


def test_user_state_uses_the_last_30_payments(session):
    for i in range(35):
        pay(session, 60 * 24 * (i + 1), amount=10 if i < 30 else 5000)
    s = state.user_state(session, "u", "p", NOW)
    assert (s["n_payments"], s["median_amount"], s["p90_amount"]) == (30, 10, 10)


def test_unknown_payer_and_payee(session):
    s = state.user_state(session, "nobody", "nowhere", NOW)
    assert (s["n_payments"], s["median_amount"], s["usual_hour"]) == (0, None, None)
    assert state.payee_state(session, "nowhere", NOW) == {
        "first_seen_ts": None, "reports_30d": 0, "risk_band": 0, "confirmed_scam": False}


def test_reports_count_distinct_explicit_reporters_in_the_window(session):
    report(session, "a", 1)
    report(session, "a", 2)  # the same reporter again
    report(session, "b", 29.9)
    report(session, "c", 30.1)  # too old
    report(session, "d", -1)  # later than the payment
    report(session, "e", 1, kind="candidate")
    assert state.payee_state(session, "p", NOW)["reports_30d"] == 2
    assert state.payee_state(session, "p", NOW)["confirmed_scam"] is False
    report(session, "f", 1)
    assert state.payee_state(session, "p", NOW)["confirmed_scam"] is True


@pytest.mark.parametrize(("band", "confirmed"), [(2, False), (3, True)])
def test_risk_band_three_confirms(session, band, confirmed):
    session.add(Payee(payee_id="p", label="p", kind="new", first_seen_ts=None, risk_band=band))
    assert state.payee_state(session, "p", NOW)["confirmed_scam"] is confirmed
