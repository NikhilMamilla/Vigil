from vigil_ml.rules import RuleResult, apply_rules


def feats(rq="pay", first=1, over=1, call=0):
    return {"req_pull": int(rq == "pull"), "req_link": int(rq == "link"), "req_qr": int(rq == "qr"),
            "is_first_payment_to_payee": first, "amount_over_10k": over, "active_call": call}


def test_no_rule_keeps_risk():
    r = apply_rules(feats("pay"), {"confirmed_scam": False}, 0.42)
    assert r == RuleResult(risk=0.42, tier_floor=None, rule_hits=[], forced_reasons=[])


def test_block_confirmed_scam_fires_with_floor_and_reasons():
    r = apply_rules(feats("pay", first=0, over=0), {"confirmed_scam": True}, 0.1)
    assert r.rule_hits == ["R_BLOCK_CONFIRMED_SCAM"]
    assert r.tier_floor == "block" and r.risk == 0.90 and r.forced_reasons == ["R04", "R08"]


def test_block_does_not_fire_when_not_confirmed():
    assert apply_rules(feats("qr", first=0), {"confirmed_scam": False}, 0.5).rule_hits == []


def test_pull_floor_fires_for_pull_and_link():
    for rq in ("pull", "link"):
        r = apply_rules(feats(rq), {"confirmed_scam": False}, 0.2)
        assert r.rule_hits == ["R_FLOOR_PULL_NEW_HIGH"] and r.tier_floor == "hold" and r.risk == 0.60
        assert r.forced_reasons == ["R02", "R09", "R01", "R10"]


def test_pull_floor_does_not_fire():
    for f in (feats("qr"), feats("pay"), feats("pull", first=0), feats("link", over=0)):
        assert apply_rules(f, {"confirmed_scam": False}, 0.2).rule_hits == []


def test_rules_only_raise_risk():
    assert apply_rules(feats("pull"), {"confirmed_scam": False}, 0.75).risk == 0.75
    assert apply_rules(feats("pay"), {"confirmed_scam": True}, 0.97).risk == 0.97


def test_both_rules_order():
    r = apply_rules(feats("link"), {"confirmed_scam": True}, 0.0)
    assert r.rule_hits == ["R_BLOCK_CONFIRMED_SCAM", "R_FLOOR_PULL_NEW_HIGH"]
    assert r.tier_floor == "block" and r.risk == 0.90
    assert r.forced_reasons == ["R04", "R08", "R02", "R09", "R01", "R10"]


def test_call_floor_needs_call_new_payee_and_large_amount():
    r = apply_rules(feats(call=1), {"confirmed_scam": False}, 0.05)
    assert r.rule_hits == ["R_FLOOR_CALL_NEW_HIGH"] and r.tier_floor == "hold" and r.risk == 0.60
    assert r.forced_reasons == ["R05", "R01", "R10"]
    for f in (feats(), feats(call=1, first=0), feats(call=1, over=0)):
        assert apply_rules(f, {"confirmed_scam": False}, 0.05).rule_hits == []
