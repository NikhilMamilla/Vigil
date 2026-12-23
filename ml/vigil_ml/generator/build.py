"""Orchestration: simulate, compute point-in-time payee columns and true drivers, write parquet."""

from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from .config import DAY, Config
from .honest import simulate_honest, simulate_users
from .scenarios import simulate_scams

IST_OFFSET = 19_800  # seconds


def iso(sec) -> np.ndarray:
    """Epoch seconds to ISO-8601 local time with the +05:30 offset."""
    s = np.datetime_as_string((np.asarray(sec, dtype=np.int64) + IST_OFFSET).astype("datetime64[s]"), unit="s")
    return np.char.add(s, "+05:30").astype(object)


def reports_30d(payee_id, ts, events: pd.DataFrame) -> np.ndarray:
    """Distinct reporter_ids per payment over events with ts - 30 days <= event_ts < ts."""
    pay = pd.DataFrame({"i": np.arange(len(ts)), "payee_id": payee_id, "ts": ts})
    pay = pay[pay["payee_id"].isin(events["payee_id"])]
    m = pay.merge(events, on="payee_id")
    m = m[(m["event_ts"] < m["ts"]) & (m["event_ts"] >= m["ts"] - 30 * DAY)]
    cnt = m.drop_duplicates(["i", "reporter_id"]).groupby("i").size()
    out = np.zeros(len(ts), dtype=np.int64)
    out[cnt.index.to_numpy()] = cnt.to_numpy()
    return out


def risk_band(static_band, reports_30d) -> np.ndarray:
    """Band at payment time: static band raised by one at 2 and again at 4 distinct reporters, capped at 3."""
    return np.minimum(3, static_band + (reports_30d >= 2) + (reports_30d >= 4)).astype(np.int64)


def payments_last_hour(payer_idx, ts) -> np.ndarray:
    """Payments by the same payer in [ts - 1h, ts), not counting the payment itself."""
    key = payer_idx.astype(np.int64) * 10**11 + ts
    order = np.argsort(key, kind="stable")
    ks = key[order]
    out = np.empty(len(ts), dtype=np.int64)
    out[order] = np.searchsorted(ks, ks, "left") - np.searchsorted(ks, ks - 3600, "left")
    return out


def generate(cfg: Config) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(cfg.seed)
    taken: set = set()
    users = simulate_users(cfg, rng, taken)
    h_pay, h_payees, h_events, h_band = simulate_honest(cfg, rng, users, taken)
    s_pay, s_payees, s_events, s_band = simulate_scams(cfg, rng, users, h_pay, h_payees, h_events, taken)

    pay = pd.concat([h_pay, s_pay], ignore_index=True)
    pay = pay.sort_values(["ts", "payer_idx"], kind="stable", ignore_index=True)
    payees = pd.concat([h_payees, s_payees], ignore_index=True)
    events = pd.concat([h_events, s_events], ignore_index=True)

    # Some reporters report the same payee twice; distinct-reporter counting must absorb these.
    rep = events[rng.random(len(events)) < cfg.repeat_report_rate].copy()
    rep["event_ts"] = rep["event_ts"] + (rng.uniform(0.5, 5, len(rep)) * DAY).astype(np.int64)
    events = pd.concat([events, rep], ignore_index=True)
    events = events.sort_values(["event_ts", "payee_id", "reporter_id"], kind="stable", ignore_index=True)

    ts = pay["ts"].to_numpy()
    payee_id = pay["payee_id"].to_numpy()
    created = pay["payee_id"].map(payees.set_index("payee_id")["created_ts"]).to_numpy()
    r30 = reports_30d(payee_id, ts, events)

    # Risk band as of payment time (mock of the DoT FRI: 0 none, 1 medium, 2 high, 3 very high).
    # One rule for every payee, from its static band and its reports at payment time only;
    # it never reads the scenario or any label.
    static = pd.concat([h_band, s_band])
    band = risk_band(pay["payee_id"].map(static).to_numpy(), r30)
    confirmed = (r30 >= 3) | (band == 3)

    # True drivers: every reason code whose condition holds on the row (scams only).
    payer_idx = pay["payer_idx"].to_numpy()
    amount = pay["amount_inr"].to_numpy()
    rq = pay["request_type"].to_numpy()
    new_payee = ~pay.duplicated(["payer_idx", "payee_id"]).to_numpy()
    usual_hour = users["usual_hour"].to_numpy()[payer_idx]
    local_hour = ((ts + IST_OFFSET) % DAY) / 3600
    d = np.abs(local_hour - usual_hour) % 24
    hour_dev = np.minimum(d, 24 - d)
    ratio = amount / users["usual_median_inr"].to_numpy()[payer_idx]
    plh = payments_last_hour(payer_idx, ts)
    conds = {
        "R01": new_payee,
        "R02": rq == "pull",
        "R03": ratio >= 3,
        "R04": r30 >= 1,
        "R05": pay["active_call"].to_numpy(),
        "R06": hour_dev >= 4,
        "R07": plh >= 3,
        "R08": band >= 2,
        "R09": (rq == "link") | (rq == "qr"),
        "R10": (amount >= 10_000) & new_payee,
    }
    is_scam = (pay["scenario"] != "honest").to_numpy()
    drivers = np.full(len(pay), "", dtype=object)
    for i in np.flatnonzero(is_scam):
        drivers[i] = ",".join(c for c, v in conds.items() if v[i])

    payments = pd.DataFrame({
        "payment_id": np.char.add("pay_", np.char.zfill(np.arange(1, len(pay) + 1).astype(str), 8)).astype(object),
        "timestamp": iso(ts),
        "payer_id": users["user_id"].to_numpy()[payer_idx],
        "payee_id": payee_id,
        "amount_inr": amount.astype(np.float64),
        "request_type": rq.astype(object),
        "active_call": pay["active_call"].to_numpy().astype(bool),
        "call_minutes": pay["call_minutes"].to_numpy().astype(np.float64),
        "payee_created_ts": iso(created),
        "payee_reports_30d": r30,
        "payee_risk_band": band,
        "payee_confirmed_scam": confirmed,
        "label_fraud": is_scam.astype(np.int64),
        "scenario": pay["scenario"].to_numpy().astype(object),
        "true_drivers": drivers,
    })
    payees = payees.sort_values("created_ts", kind="stable", ignore_index=True)
    payees["created_ts"] = iso(payees["created_ts"])
    events["event_ts"] = iso(events["event_ts"])
    return {
        "payments": payments,
        "users": users.drop(columns=["victim_weight"]),
        "payees": payees[["payee_id", "kind", "created_ts"]],
        "report_events": events[["payee_id", "reporter_id", "event_ts"]],
    }


def write(tables: dict[str, pd.DataFrame], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        pq.write_table(pa.Table.from_pandas(df, preserve_index=False), out / f"{name}.parquet")
