"""Scam scenarios: impersonation, pull_trap, mule (with a mule pool). Times are epoch seconds."""

import numpy as np
import pandas as pd

from .config import DAY, Config
from .honest import hex_ids


def _usual_hour_ts(cfg, rng, users, v):
    hour = rng.normal(users["usual_hour"].to_numpy()[v], users["hour_sd"].to_numpy()[v]) % 24
    return cfg.start_epoch + rng.integers(0, cfg.days, len(v)) * DAY + (hour * 3600).astype(np.int64)


def _call(rng, n, rate, lo, hi):
    call = rng.random(n) < rate
    return call, np.where(call, np.round(rng.uniform(lo, hi, n), 1), 0.0)


def _prior_reports(rng, users, payee, victim, ts, created, max_reports):
    """0..max_reports reports by other users before the payment, after the payee was created."""
    k = rng.integers(0, max_reports + 1, len(payee))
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
        prior = _prior_reports(rng, users, payee, v, ts, created, max_reports)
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


def simulate_scams(cfg: Config, rng: np.random.Generator, users: pd.DataFrame, n_honest: int, taken: set):
    n_scam = int(round(n_honest * cfg.scam_rate / (1 - cfg.scam_rate)))
    counts = rng.multinomial(n_scam, cfg.scenario_mix)
    parts = [_scenario(cfg, rng, users, taken, int(c), name)
             for c, name in zip(counts, ("impersonation", "pull_trap", "mule"))]
    payments = pd.concat([p[0] for p in parts], ignore_index=True)
    payees = pd.concat([p[1] for p in parts], ignore_index=True)
    events = pd.concat([p[2] for p in parts], ignore_index=True)
    band = pd.concat([p[3] for p in parts])
    return payments, payees, events, band
