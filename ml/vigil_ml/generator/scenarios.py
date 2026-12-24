"""Scam scenarios: impersonation, pull_trap, mule (with a mule pool) and compromised contacts.

Times are epoch seconds. A victim is only scammed on or after the day they joined.
"""

import numpy as np
import pandas as pd

from .config import DAY, Config
from .honest import hex_ids


def _usual_hour_ts(cfg, rng, users, v, first_day=None):
    """A time on a random day from first_day (default: the victim's join day) at the victim's usual hour."""
    hour = rng.normal(users["usual_hour"].to_numpy()[v], users["hour_sd"].to_numpy()[v]) % 24
    d0 = users["join_day"].to_numpy()[v] if first_day is None else first_day
    day = d0 + (rng.random(len(v)) * (cfg.days - d0)).astype(np.int64)
    return cfg.start_epoch + day * DAY + (hour * 3600).astype(np.int64)


def _call(rng, n, rate, lo, hi):
    call = rng.random(n) < rate
    return call, np.where(call, np.round(rng.uniform(lo, hi, n), 1), 0.0)


def _prior_reports(rng, users, payee, victim, ts, created, k):
    """k[i] reports by other users before payment i, after the payee was created."""
    rows = np.repeat(np.arange(len(payee)), k)
    span = np.minimum(29.5 * DAY, ts[rows] - created[rows] - 60)
    other = (victim[rows] + rng.integers(1, len(users), len(rows))) % len(users)
    return pd.DataFrame({
        "payee_id": payee[rows],
        "reporter_id": users["user_id"].to_numpy()[other],
        "event_ts": ts[rows] - 60 - (rng.random(len(rows)) * span).astype(np.int64),
    })


def _scenario(cfg, rng, users, taken, n, name):
    """One scenario's payments, payees, report events and static payee bands."""
    U = len(users)
    w = users["victim_weight"].to_numpy()
    p = w / w.sum()
    replace = not (name == "mule" and n <= U)  # mule victims are distinct so each pays its mule once
    v = rng.choice(U, size=n, p=p, replace=replace)
    med = users["usual_median_inr"].to_numpy()[v]
    payee = hex_ids(rng, n, "p_", 12, taken) if name != "mule" else None

    if name == "impersonation":
        odd = rng.random(n) < 0.6  # evening or unusual hour, 19:00 to 05:00
        ts = _usual_hour_ts(cfg, rng, users, v)
        day0 = cfg.start_epoch + (ts - cfg.start_epoch) // DAY * DAY
        ts = np.where(odd, day0 + (rng.uniform(19, 29, n) % 24 * 3600).astype(np.int64), ts)
        amount = np.maximum(5000, med * rng.uniform(3, 15, n))
        call, minutes = _call(rng, n, 1.0, 5, 45)
        rq = rng.choice(np.array(["pay", "qr"]), size=n, p=[0.8, 0.2])
        max_reports = 1
    elif name == "pull_trap":
        ts = _usual_hour_ts(cfg, rng, users, v)
        amount = np.maximum(500, med * rng.uniform(1, 8, n))
        call, minutes = _call(rng, n, 0.3, 2, 30)
        rq = rng.choice(np.array(["pull", "link", "qr"]), size=n, p=[0.4, 0.4, 0.2])
        max_reports = 2
    else:  # mule
        n_mules = -(-n // cfg.mule_victims_per_mule)
        mule_ids = hex_ids(rng, n_mules, "p_", 12, taken)
        mule_created = rng.integers(cfg.start_epoch - 3 * DAY, cfg.end_epoch - DAY, n_mules)
        which = rng.integers(0, n_mules, n)
        payee, created = mule_ids[which], mule_created[which]
        lo = np.maximum(cfg.start_epoch, created + DAY // 10)
        hi = np.minimum(cfg.end_epoch, created + int(13.9 * DAY))  # mules are always under 14 days old
        # A victim who joins after the mule's active window is swapped for an unused victim who had joined.
        join_ts = cfg.start_epoch + users["join_day"].to_numpy() * DAY
        bad = np.flatnonzero(join_ts[v] >= hi)
        if len(bad):
            spare = np.setdiff1d(np.arange(U), v) if not replace else np.arange(U)
            for i in bad:
                ok = spare[join_ts[spare] < hi[i]]
                pick = rng.choice(ok, p=w[ok] / w[ok].sum())
                v[i] = pick
                if not replace:
                    spare = spare[spare != pick]
            med = users["usual_median_inr"].to_numpy()[v]
        lo = np.maximum(lo, join_ts[v])
        ts = lo + (rng.random(n) * (hi - lo)).astype(np.int64)
        amount = med * rng.uniform(2, 10, n)
        call, minutes = _call(rng, n, 0.2, 2, 30)
        rq = rng.choice(np.array(["pay", "qr"]), size=n, p=[0.75, 0.25])

    # Noise: 20% of scams mask one signal (no call, or an amount only 1.5x the usual).
    mask = rng.random(n) < cfg.mask_rate
    mask_call = mask & (rng.random(n) < 0.5)
    mask_amount = mask & ~mask_call
    call, minutes = call & ~mask_call, np.where(mask_call, 0.0, minutes)
    amount = np.maximum(1.0, np.round(np.where(mask_amount, med * 1.5, amount)))
    if name == "impersonation":  # high-value share: log-uniform 25,000 to 100,000, overriding the rules above
        high = rng.random(n) < cfg.impersonation_high_value_share
        amount = np.where(high, np.round(np.exp(rng.uniform(np.log(25_000), np.log(100_000), n))), amount)

    if name == "mule":
        payees = pd.DataFrame({"payee_id": mule_ids, "kind": "mule", "created_ts": mule_created})
        prior = None
        band = pd.Series(rng.choice(3, size=n_mules, p=[0.6, 0.3, 0.1]), index=mule_ids)
    else:
        # Most scam accounts are new; a share are older or compromised accounts (30 to 400 days).
        old = rng.random(n) < cfg.scam_old_payee_share
        age_days = np.where(old, rng.uniform(30, 400, n), rng.uniform(0.5, 60, n))
        created = ts - (age_days * DAY).astype(np.int64)
        payees = pd.DataFrame({"payee_id": payee, "kind": "person", "created_ts": created})
        # Earlier reports from other users with probability scam_prior_report_prob (1, or 1 to max_reports).
        has_prior = rng.random(n) < cfg.scam_prior_report_prob
        k = np.where(has_prior, rng.integers(1, max_reports + 1, n), 0)
        prior = _prior_reports(rng, users, payee, v, ts, created, k)
        band = pd.Series(rng.choice(3, size=n, p=[0.6, 0.3, 0.1]), index=payee)

    # Every victim reports the payee 1 to 3 days after paying.
    victim_reports = pd.DataFrame({
        "payee_id": payee,
        "reporter_id": users["user_id"].to_numpy()[v],
        "event_ts": ts + (rng.uniform(1, 3, n) * DAY).astype(np.int64),
    })
    payments = pd.DataFrame({
        "payer_idx": v, "payee_id": payee, "ts": ts, "amount_inr": amount,
        "request_type": rq, "active_call": call, "call_minutes": minutes, "scenario": name,
    })
    return payments, payees, pd.concat([e for e in (prior, victim_reports) if e is not None], ignore_index=True), band


def _compromised(cfg, rng, users, h_pay, h_payees, h_events, n_by_scenario):
    """Scams paid to an honest person payee the victim already paid at least twice (hijacked contact).

    The payee keeps its honest account and band, has no earlier report events, is used once, and gets
    0 or 1 extra prior report plus the victim's report 1 to 3 days later.
    """
    person = set(h_payees.loc[h_payees["kind"] == "person", "payee_id"]) - set(h_events["payee_id"])
    hp = h_pay[h_pay["payee_id"].isin(person)].sort_values(["payer_idx", "payee_id", "ts"], kind="stable")
    second_ts = hp.groupby(["payer_idx", "payee_id"], sort=True)["ts"].nth(1)
    pairs = hp.loc[second_ts.index, ["payer_idx", "payee_id"]].assign(t2=second_ts.to_numpy())
    pairs = pairs[pairs["t2"] < cfg.end_epoch - DAY]  # room for a scam on a later day
    by_payer: dict[int, list[tuple[str, int]]] = {}
    for payer, payee, t2 in pairs.itertuples(index=False):
        by_payer.setdefault(int(payer), []).append((payee, int(t2)))

    w = users["victim_weight"].to_numpy()
    eligible = np.array(sorted(by_payer))
    p = w[eligible] / w[eligible].sum()
    remaining = sum(len(o) for o in by_payer.values())
    if remaining < sum(n_by_scenario.values()):
        raise RuntimeError(f"Only {remaining} eligible contacts for {sum(n_by_scenario.values())} compromised-contact scams")
    rows = []
    for name, n in n_by_scenario.items():
        for _ in range(n):
            while True:  # a victim without an unused eligible payee is replaced by another victim
                payer = int(rng.choice(eligible, p=p))
                options = by_payer[payer]
                if options:
                    break
            payee, t2 = options.pop(int(rng.integers(0, len(options))))
            rows.append((name, payer, payee, t2))

    n = len(rows)
    name = np.array([r[0] for r in rows], dtype=object)
    v = np.array([r[1] for r in rows], dtype=np.int64)
    payee = np.array([r[2] for r in rows], dtype=object)
    t2 = np.array([r[3] for r in rows], dtype=np.int64)
    first_day = (t2 - cfg.start_epoch) // DAY + 1  # strictly after the second earlier payment
    ts = _usual_hour_ts(cfg, rng, users, v, first_day)
    med = users["usual_median_inr"].to_numpy()[v]
    amount = np.maximum(1.0, np.round(med * rng.uniform(3, 10, n)))
    rq = rng.choice(np.array(["pull", "pay"]), size=n, p=[0.6, 0.4])
    call = rng.random(n) < 0.5
    lo_min, hi_min = np.where(name == "impersonation", 5, 2), np.where(name == "impersonation", 45, 30)
    minutes = np.where(call, np.round(lo_min + rng.random(n) * (hi_min - lo_min), 1), 0.0)
    created = h_payees.set_index("payee_id").loc[payee, "created_ts"].to_numpy()
    prior = _prior_reports(rng, users, payee, v, ts, created, rng.integers(0, 2, n))
    victim_reports = pd.DataFrame({
        "payee_id": payee,
        "reporter_id": users["user_id"].to_numpy()[v],
        "event_ts": ts + (rng.uniform(1, 3, n) * DAY).astype(np.int64),
    })
    payments = pd.DataFrame({
        "payer_idx": v, "payee_id": payee, "ts": ts, "amount_inr": amount,
        "request_type": rq, "active_call": call, "call_minutes": minutes, "scenario": name,
    })
    return payments, pd.concat([prior, victim_reports], ignore_index=True)


def simulate_scams(cfg: Config, rng: np.random.Generator, users: pd.DataFrame, h_pay: pd.DataFrame,
                   h_payees: pd.DataFrame, h_events: pd.DataFrame, taken: set):
    n_scam = int(round(len(h_pay) * cfg.scam_rate / (1 - cfg.scam_rate)))
    counts = rng.multinomial(n_scam, cfg.scenario_mix)
    # Compromised contacts replace scams taken equally from impersonation and pull_trap.
    n_comp = int(round(cfg.compromised_contact_share * n_scam))
    comp = {"impersonation": min(int(counts[0]), n_comp - n_comp // 2), "pull_trap": min(int(counts[1]), n_comp // 2)}
    counts = counts - np.array([comp["impersonation"], comp["pull_trap"], 0])
    parts = [_scenario(cfg, rng, users, taken, int(c), name)
             for c, name in zip(counts, ("impersonation", "pull_trap", "mule"))]
    c_pay, c_events = _compromised(cfg, rng, users, h_pay, h_payees, h_events, comp)
    payments = pd.concat([p[0] for p in parts] + [c_pay], ignore_index=True)
    payees = pd.concat([p[1] for p in parts], ignore_index=True)
    events = pd.concat([p[2] for p in parts] + [c_events], ignore_index=True)
    band = pd.concat([p[3] for p in parts])
    return payments, payees, events, band
