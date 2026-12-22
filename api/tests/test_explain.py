import pytest

from app.config import FEATURES
from app.services import explain


def features(**changes) -> dict:
    return {**dict.fromkeys(FEATURES, 0), **changes}


def drivers(**contributions) -> list[dict]:
    return [{"feature": f, "contribution": c} for f, c in contributions.items()]


def codes(*args) -> list[str]:
    return [r["code"] for r in explain.reasons(*args)]


@pytest.mark.parametrize(("code", "true_case", "false_case"), [
    ("R01", {"is_first_payment_to_payee": 1}, {}),
    ("R02", {"req_pull": 1}, {"req_link": 1}),
    ("R03", {"amount_ratio_median": 3}, {"amount_ratio_median": 2.99}),
    ("R04", {"payee_reports_30d": 1}, {}),
    ("R05", {"active_call": 1}, {"call_minutes": 5}),
    ("R06", {"hour_deviation": 4}, {"hour_deviation": 3.99}),
    ("R07", {"payments_last_hour": 3}, {"payments_last_hour": 2}),
    ("R08", {"payee_risk_band": 2}, {"payee_risk_band": 1}),
    ("R09", {"req_qr": 1}, {"req_pull": 1}),
    ("R10", {"high_value_new_payee": 1}, {"amount_over_10k": 1}),
])
def test_show_if_boundary_per_code(code, true_case, false_case):
    assert explain.shows(code, features(**true_case))
    assert not explain.shows(code, features(**false_case))


def test_link_also_shows_r09():
    assert explain.shows("R09", features(req_link=1))


def test_every_contract_feature_and_anomaly_score_has_a_code():
    assert set(explain.CODE_OF_FEATURE) == {*FEATURES, "anomaly_score"}


def test_driver_contributions_are_summed_per_code():
    f = features(active_call=1, req_pull=1)
    # R05 = 0.2 + 0.2 beats R02 = 0.3 only if its two features are summed.
    assert codes(f, drivers(req_pull=0.3, active_call=0.2, call_minutes=0.2), [], "hold", "en") == ["R05", "R02"]


def test_anomaly_score_counts_toward_r03():
    f = features(amount_ratio_median=5)
    assert codes(f, drivers(anomaly_score=0.1), [], "hold", "en") == ["R03"]


def test_untrue_and_non_positive_drivers_are_dropped():
    f = features(req_pull=1, active_call=1)
    given = drivers(req_pull=0.1, active_call=-0.4, payee_risk_band=0.9)
    assert codes(f, given, [], "hold", "en") == ["R02"]


def test_forced_reasons_come_first_filtered_and_deduplicated():
    f = features(req_pull=1, is_first_payment_to_payee=1, active_call=1)
    given = drivers(active_call=0.9, req_pull=0.5)
    # R09 is forced but untrue here, and R02 is both forced and driven.
    assert codes(f, given, ["R02", "R09", "R01"], "hold", "en") == ["R02", "R01", "R05"]


@pytest.mark.parametrize(("tier", "count"), [("allow", 0), ("nudge", 1), ("hold", 3), ("block", 3)])
def test_cap_per_tier(tier, count):
    f = features(req_pull=1, active_call=1, payee_reports_30d=1, payee_risk_band=2)
    given = drivers(req_pull=1, active_call=1, payee_reports_30d=1, payee_risk_band=1)
    assert len(codes(f, given, [], tier, "en")) == count


def test_language_with_english_fallback(monkeypatch):
    f = features(req_pull=1, active_call=1)
    given = drivers(req_pull=0.5, active_call=0.2)
    monkeypatch.setitem(explain.CODES["R02"], "hi", "translated")
    monkeypatch.setitem(explain.CODES["R05"], "hi", "")
    texts = [r["text"] for r in explain.reasons(f, given, [], "hold", "hi")]
    assert texts == ["translated", explain.CODES["R05"]["en"]]
