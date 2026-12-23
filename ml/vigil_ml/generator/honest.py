"""Users and honest payments. Times are int64 epoch seconds until build.py formats them."""

import numpy as np
import pandas as pd

from .config import DAY, REQUEST_TYPES, Config
from .personas import PERSONAS


def hex_ids(rng: np.random.Generator, n: int, prefix: str, width: int, taken: set) -> np.ndarray:
    """n unique ids like prefix + width hex chars, never colliding with ids in taken."""
    out: list[str] = []
    while len(out) < n:
        for c in rng.integers(0, 16**width, size=n - len(out), dtype=np.int64):
            s = f"{prefix}{c:0{width}x}"
            if s not in taken:
                taken.add(s)
                out.append(s)
    return np.array(out, dtype=object)


def simulate_users(cfg: Config, rng: np.random.Generator, taken: set) -> pd.DataFrame:
    names = list(PERSONAS)
    persona = rng.choice(names, size=cfg.users, p=[PERSONAS[n]["weight"] for n in names])
    p = {k: np.array([PERSONAS[x][k] for x in persona]) for k in PERSONAS["salaried"] if k != "mix"}
    mix = np.array([PERSONAS[x]["mix"] for x in persona])
    scale = np.exp(rng.normal(0, 0.3, cfg.users))
    users = pd.DataFrame({
        "user_id": hex_ids(rng, cfg.users, "u_", 8, taken),
        "persona": persona,
        "payments_per_day": p["payments_per_day"] * np.exp(rng.normal(0, 0.3, cfg.users)),
        "spend_scale": scale,
        "daily_median_inr": p["daily_median_inr"] * scale,
        "daily_sigma": p["daily_sigma"],
        "bill_median_inr": p["bill_median_inr"] * scale,
        "bill_sigma": p["bill_sigma"],
        "large_median_inr": p["large_median_inr"] * scale,
        "large_sigma": p["large_sigma"],
        "mix_daily": mix[:, 0],
        "mix_bill": mix[:, 1],
        "mix_large": mix[:, 2],
        "usual_hour": (p["usual_hour"] + rng.normal(0, 1.5, cfg.users)) % 24,
        "hour_sd": p["hour_sd"],
        "late_night_rate": p["late_night_rate"],
        "pool_size": p["pool_size"],
        "call_rate": p["call_rate"],
        "merchant_share": p["merchant_share"],
        "victim_weight": p["victim_weight"],
    })
    # Typical payment size used to scale scam amounts; parametric, so it never looks at future payments.
    users["usual_median_inr"] = users["daily_median_inr"]
    # Late joiners start on a random day between 0 and days - 10 and pay nothing before it.
    late = rng.random(cfg.users) < cfg.late_joiner_share
    users["join_day"] = np.where(late, rng.integers(0, max(0, cfg.days - 10) + 1, cfg.users), 0)
    return users


def simulate_honest(cfg: Config, rng: np.random.Generator, users: pd.DataFrame, taken: set):
    """Returns (payments, payees, report_events, payee_band) for honest activity."""
    start = cfg.start_epoch
    active_days = cfg.days - users["join_day"].to_numpy()
    counts = rng.poisson(users["payments_per_day"].to_numpy() * active_days)
    uidx = np.repeat(np.arange(len(users)), counts)
    n = len(uidx)

    def col(name):
        return users[name].to_numpy()[uidx]

    hour = rng.normal(col("usual_hour"), col("hour_sd")) % 24
    late = rng.random(n) < col("late_night_rate")
    hour[late] = rng.uniform(0, 5, late.sum())
    join = col("join_day")
    day = join + (rng.random(n) * (cfg.days - join)).astype(np.int64)
    ts = start + day * DAY + (hour * 3600).astype(np.int64)
    order = np.lexsort((ts, uidx))  # uidx is already grouped, so this only sorts time within a user
    ts = ts[order]

    # Payees. Each user acquires payees over time; the j-th acquired payee is that user's ordinal j.
    # A row is "new" with probability honest_new_payee_rate (always for a user's first payment);
    # otherwise it repeats one of the first pool_size acquired payees with P(rank r) ~ 1/r.
    first = np.r_[True, uidx[1:] != uidx[:-1]]
    new = first | (rng.random(n) < cfg.honest_new_payee_rate)
    cs = np.cumsum(new)
    row_start = np.maximum.accumulate(np.where(first, np.arange(n), 0))
    offset = cs[row_start] - 1  # global index of this user's ordinal 0 among new rows
    k = cs - offset  # payees acquired so far, including this row
    m = np.minimum(k, col("pool_size"))
    rank = np.clip(np.floor((m + 1.0) ** rng.random(n)), 1, m).astype(np.int64)
    ordinal = np.where(new, k - 1, rank - 1)

    # Amount: pick a component (daily / bill / large), then a lognormal draw. First-time payments
    # weight the large component by honest_new_payee_large_boost (then renormalise).
    md, mb, ml = col("mix_daily"), col("mix_bill"), col("mix_large")
    ml = np.where(new, ml * cfg.honest_new_payee_large_boost, ml)
    total = md + mb + ml
    u = rng.random(n) * total
    comp = np.where(u < md, 0, np.where(u < md + mb, 1, 2))
    med = np.choose(comp, [col("daily_median_inr"), col("bill_median_inr"), col("large_median_inr")])
    sig = np.choose(comp, [col("daily_sigma"), col("bill_sigma"), col("large_sigma")])
    amount = np.maximum(1.0, np.round(med * np.exp(rng.normal(0, 1, n) * sig)))

    ni = np.flatnonzero(new)
    is_merchant = rng.random(len(ni)) < col("merchant_share")[ni]
    merchant_ids = hex_ids(rng, cfg.n_merchants, "p_", 12, taken)
    merchant_offset = rng.integers(0, cfg.n_merchants, len(users))
    new_payee = np.empty(len(ni), dtype=object)
    new_payee[is_merchant] = merchant_ids[(merchant_offset[uidx[ni[is_merchant]]] + ordinal[ni[is_merchant]]) % cfg.n_merchants]
    n_person = int((~is_merchant).sum())
    new_payee[~is_merchant] = hex_ids(rng, n_person, "p_", 12, taken)
    payee_id = new_payee[offset + ordinal]

    used_merchants = np.unique(new_payee[is_merchant].astype(str))
    person_ids = new_payee[~is_merchant]
    # Person account age at its first payment: most are 30 to 1500 days old, a share are honest
    # people with new UPI accounts (1 to 30 days), so account age alone does not separate the classes.
    young = rng.random(n_person) < cfg.honest_young_person_share
    person_age_days = np.where(young, rng.uniform(1, 30, n_person), rng.uniform(30, 1500, n_person))
    person_created = ts[ni[~is_merchant]] - (person_age_days * DAY).astype(np.int64)
    payees = pd.concat([
        pd.DataFrame({"payee_id": used_merchants, "kind": "known_merchant",
                      "created_ts": start - rng.uniform(60, 2000, len(used_merchants)).astype(np.int64) * DAY}),
        pd.DataFrame({"payee_id": person_ids, "kind": "person", "created_ts": person_created}),
    ], ignore_index=True)
    # Static fraud-indicator band: mostly 0, some 1, a few false-positive 2. Honest band 3 is zero by
    # design so the confirmed-scam block rule never fires on an honest payment through the band.
    u = rng.random(len(payees))
    band = pd.Series(np.where(u < cfg.honest_risk_band2_rate, 2,
                              np.where(u < cfg.honest_risk_band2_rate + cfg.honest_risk_band1_rate, 1, 0)).astype(np.int64),
                     index=payees["payee_id"].to_numpy())

    # Some honest person payees carry one earlier report, filed after the account was created; a share
    # of those get a second report from a different user. Never more than 2 distinct reporters.
    n_rep = int(round(cfg.honest_reported_payee_share * n_person))
    pick = rng.choice(n_person, size=n_rep, replace=False) if n_rep else np.array([], dtype=np.int64)
    second = rng.random(n_rep) < cfg.honest_second_report_share
    reporter1 = rng.integers(0, len(users), n_rep)
    reporter2 = (reporter1 + rng.integers(1, len(users), n_rep)) % len(users)
    rows = np.r_[np.arange(n_rep), np.flatnonzero(second)]
    lo = np.maximum(start - 15 * DAY, person_created[pick[rows]] + 3600)
    events = pd.DataFrame({
        "payee_id": person_ids[pick[rows]],
        "reporter_id": users["user_id"].to_numpy()[np.r_[reporter1, reporter2[second]]],
        "event_ts": lo + (rng.random(len(rows)) * (cfg.end_epoch - lo)).astype(np.int64),
    })

    rq = rng.choice(np.array(REQUEST_TYPES), size=n, p=cfg.honest_request_mix)
    call = rng.random(n) < col("call_rate")
    long_call = rng.random(n) < cfg.honest_long_call_share
    minutes = np.where(long_call, rng.uniform(20, 60, n), rng.uniform(1, 20, n))
    payments = pd.DataFrame({
        "payer_idx": uidx,
        "payee_id": payee_id,
        "ts": ts,
        "amount_inr": amount,
        "request_type": rq,
        "active_call": call,
        "call_minutes": np.where(call, np.round(minutes, 1), 0.0),
        "scenario": "honest",
    })
    return payments, payees, events, band
