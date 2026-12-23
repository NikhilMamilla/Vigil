"""QA report for generated data: python -m vigil_ml.generator.qa --in ml/data/raw --out ml/reports/data_qa.md"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .build import reports_30d
from .config import REASON_CODES

LABELS = {0: "honest", 1: "scam"}


def load(src: Path) -> dict[str, pd.DataFrame]:
    return {n: pd.read_parquet(src / f"{n}.parquet") for n in ("payments", "users", "payees", "report_events")}


def epoch(iso_series: pd.Series) -> np.ndarray:
    return pd.to_datetime(iso_series, format="ISO8601").astype("int64").to_numpy() // 10**9


def id_violations(t: dict[str, pd.DataFrame]) -> tuple[int, int]:
    """(ids checked, violations) for the API identifier rules: <= 64 chars, payer and reporter ids not cand_."""
    p, ev = t["payments"], t["report_events"]
    payers = pd.Series(p["payer_id"].unique())
    payees = pd.Series(np.union1d(p["payee_id"].unique(), t["payees"]["payee_id"].unique()))
    reporters = pd.Series(ev["reporter_id"].unique())
    checked = len(payers) + len(payees) + len(reporters)
    bad = (
        (payers.str.len() > 64) | payers.str.startswith("cand_")
    ).sum() + (payees.str.len() > 64).sum() + (
        (reporters.str.len() > 64) | reporters.str.startswith("cand_")
    ).sum()
    return checked, int(bad)


def checks(t: dict[str, pd.DataFrame], target_scam_rate: float = 0.005) -> list[tuple[str, bool]]:
    p, ev = t["payments"], t["report_events"]
    ts, created = epoch(p["timestamp"]), epoch(p["payee_created_ts"])
    honest = p[p["label_fraud"] == 0]
    scam = p[p["label_fraud"] == 1]
    mix = honest["request_type"].value_counts(normalize=True)
    valid = set(REASON_CODES)
    recount = reports_30d(p["payee_id"].to_numpy(), ts, ev.assign(event_ts=epoch(ev["event_ts"])))
    return [
        ("Fraud rate within +/- 40% of the target", abs(p["label_fraud"].mean() / target_scam_rate - 1) <= 0.4),
        ("No payment before its payee's created_ts", bool((ts >= created).all())),
        ("payee_reports_30d matches a recount of distinct earlier reporters", bool((recount == p["payee_reports_30d"].to_numpy()).all())),
        ("payee_confirmed_scam only when reports_30d >= 3 or risk band 3",
         bool((~p["payee_confirmed_scam"] | (p["payee_reports_30d"] >= 3) | (p["payee_risk_band"] == 3)).all())),
        (f"payee_confirmed_scam on at most 0.02% of honest payments (measured {honest['payee_confirmed_scam'].mean():.4%})",
         honest["payee_confirmed_scam"].mean() <= 0.0002),
        ("Honest request mix within tolerance (pay 70, qr 26, link 2.5, pull 1.5)",
         abs(mix.get("pay", 0) - 0.70) < 0.02 and abs(mix.get("qr", 0) - 0.26) < 0.02
         and abs(mix.get("link", 0) - 0.025) < 0.01 and abs(mix.get("pull", 0) - 0.015) < 0.01),
        ("Every scam row has non-empty true_drivers made of R01..R10",
         bool(scam["true_drivers"].map(lambda s: bool(s) and set(s.split(",")) <= valid).all())),
        ("Honest rows have empty true_drivers", bool((honest["true_drivers"] == "").all())),
        ("Repeat reports by the same reporter exist (de-duplication exercised)", bool(ev.duplicated(["payee_id", "reporter_id"]).any())),
        ("Identifier rules hold (<= 64 chars, no cand_ payer or reporter ids)", id_violations(t)[1] == 0),
    ]


def hardening(t: dict[str, pd.DataFrame]) -> dict[str, str]:
    """Measured values for the M2.1 overlap mechanisms."""
    p, ev, users = t["payments"], t["report_events"], t["users"]
    ts = epoch(p["timestamp"])
    first = ~p.duplicated(["payer_id", "payee_id"])
    scam, honest = p["label_fraud"] == 1, p["label_fraud"] == 0
    first_event = ev.assign(t=epoch(ev["event_ts"])).groupby("payee_id")["t"].min()
    non_mule_new = scam & first & p["scenario"].isin(["impersonation", "pull_trap"])
    prior = pd.Series(ts, index=p.index)[non_mule_new] > p.loc[non_mule_new, "payee_id"].map(first_event)
    persons = set(t["payees"].loc[t["payees"]["kind"] == "person", "payee_id"])
    honest_only = (set(p.loc[honest, "payee_id"]) & persons) - set(p.loc[scam, "payee_id"])
    hev = ev[ev["payee_id"].isin(honest_only)]
    calls = p[honest & p["active_call"]]
    big = p["amount_inr"] >= 10_000
    start = ts.min() - (ts.min() + 19_800) % 86_400  # IST midnight of the first day (day 0)
    joined = start + p["payer_id"].map(users.set_index("user_id")["join_day"]).to_numpy() * 86_400
    return {
        "Compromised-contact scams (scam paid to an existing payee)": f"{(scam & ~first).sum():,} ({(scam & ~first).sum() / scam.sum():.2%} of scams)",
        "Honest on-call payments with a call over 20 minutes": _pct((calls["call_minutes"] > 20).mean()),
        "New non-mule scam payees with earlier reports": _pct(prior.mean()),
        "Honest-only person payees with a report": f"{hev['payee_id'].nunique():,} ({hev['payee_id'].nunique() / len(honest_only):.2%})",
        "Most distinct reporters on an honest-only payee": str(int(hev.groupby("payee_id")["reporter_id"].nunique().max())),
        "Honest payments >= 10,000 INR, first-time vs repeat": f"{_pct(big[honest & first].mean())} vs {_pct(big[honest & ~first].mean())}",
        "Late joiners (join_day > 0)": f"{(users['join_day'] > 0).sum():,} of {len(users):,} users",
        "Payments before the payer joined": f"{int((ts < joined).sum())}",
    }


def _pct(x: float) -> str:
    return f"{x:.2%}"


def _table(df: pd.DataFrame) -> str:
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join([df.index.name or ""] + cols) + " |", "|" + "---|" * (len(cols) + 1)]
    for idx, row in df.iterrows():
        lines.append("| " + " | ".join([str(idx)] + [str(v) for v in row]) + " |")
    return "\n".join(lines)


def report(t: dict[str, pd.DataFrame]) -> str:
    p = t["payments"].copy()
    p["label"] = p["label_fraud"].map(LABELS)
    p["new_payee"] = ~p.duplicated(["payer_id", "payee_id"])
    p["hour"] = p["timestamp"].str.slice(11, 13).astype(int)
    p = p.merge(t["users"][["user_id", "persona"]], left_on="payer_id", right_on="user_id")
    honest = p[p["label_fraud"] == 0]
    scam = p[p["label_fraud"] == 1]
    n_checked, n_bad = id_violations(t)
    results = checks(t)

    out = ["All figures are from synthetic data.", "", "# Synthetic data QA report", "",
           "Measured on synthetic data generated by `python -m vigil_ml.generator`.", "",
           "## Totals", "",
           f"- Payments: {len(p):,}",
           f"- Users: {len(t['users']):,}; payees: {len(t['payees']):,}; report events: {len(t['report_events']):,}",
           f"- Scam payments: {len(scam):,}",
           f"- Fraud rate overall: {_pct(p['label_fraud'].mean())}", "",
           "## Sanity checks", ""]
    out += [f"- [{'x' if ok else ' '}] {name}" for name, ok in results]
    out += ["", "## Honest hard negatives", "",
            f"- Honest QR share: {_pct((honest['request_type'] == 'qr').mean())}",
            f"- Honest pull share: {_pct((honest['request_type'] == 'pull').mean())}",
            f"- Honest link share: {_pct((honest['request_type'] == 'link').mean())}",
            f"- Honest on-call share: {_pct(honest['active_call'].mean())}",
            f"- Honest payments of 10,000 INR or more: {_pct((honest['amount_inr'] >= 10_000).mean())}",
            f"- Honest new-payee share: {_pct(honest['new_payee'].mean())}",
            f"- Honest payments with payee_reports_30d >= 1: {_pct((honest['payee_reports_30d'] >= 1).mean())}",
            f"- Honest payments with payee_risk_band 1: {_pct((honest['payee_risk_band'] == 1).mean())}", "",
            "## payee_confirmed_scam", "",
            f"- Among honest payments: {honest['payee_confirmed_scam'].mean():.4%} (limit 0.02%)",
            f"- Among scam payments: {_pct(scam['payee_confirmed_scam'].mean())}", "",
            "## Identifier checks", "",
            f"- IDs checked (distinct payer, payee and reporter ids): {n_checked:,}",
            f"- Violations (longer than 64 chars, or payer/reporter id starting with cand_): {n_bad}", ""]

    by_s = p.groupby("scenario").size().rename("rows").to_frame()
    by_s["share_of_all"] = (by_s["rows"] / len(p)).map(_pct)
    out += ["## Fraud by scenario", "", _table(by_s), ""]

    by_p = p.groupby("persona")["label_fraud"].agg(rows="size", scams="sum", fraud_rate="mean")
    by_p["fraud_rate"] = by_p["fraud_rate"].map(_pct)
    out += ["## Fraud rate by persona", "", _table(by_p), ""]

    q = p.groupby("label")["amount_inr"].quantile([0.1, 0.25, 0.5, 0.75, 0.9, 0.99]).unstack().round(0)
    q.columns = [f"p{int(c * 100)}" for c in q.columns]
    out += ["## Amount quantiles by label (INR)", "", _table(q), ""]

    rq = pd.crosstab(p["label"], p["request_type"], normalize="index").map(_pct)
    out += ["## request_type mix by label", "", _table(rq), ""]

    rates = p.groupby("label").agg(active_call=("active_call", "mean"), new_payee=("new_payee", "mean")).map(_pct)
    out += ["## Active call and new payee rate by label", "", _table(rates), ""]

    hist = pd.crosstab(p["hour"], p["label"], normalize="columns").map(_pct)
    out += ["## Hour of day (IST) by label, share of each label's payments", "", _table(hist), ""]

    out += ["## Hardening mechanisms", ""] + [f"- {k}: {v}" for k, v in hardening(t).items()] + [""]

    age = (epoch(p["timestamp"]) - epoch(p["payee_created_ts"])) / 86_400
    p["payee_age"] = pd.cut(age, [-np.inf, 7, 30, 90, np.inf], right=False,
                            labels=["under 7 days", "7 to 30 days", "30 to 90 days", "over 90 days"])
    ages = pd.crosstab(p["payee_age"], p["label"], normalize="columns").map(_pct)
    out += ["## Payee account age at payment by label, share of each label's payments", "", _table(ages), ""]

    bands = pd.crosstab(p["payee_risk_band"], p["label"], normalize="columns").map(_pct)
    out += ["## payee_risk_band at payment by label, share of each label's payments", "", _table(bands), ""]

    drv = scam["true_drivers"].str.split(",").explode().value_counts().rename("scam_rows").to_frame()
    drv["share"] = (drv["scam_rows"] / len(scam)).map(_pct)
    drv.index.name = "code"
    out += ["## true_drivers frequency among scam rows", "", _table(drv.sort_index()), ""]
    return "\n".join(out)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m vigil_ml.generator.qa")
    ap.add_argument("--in", dest="src", type=Path, default=Path("ml/data/raw"))
    ap.add_argument("--out", type=Path, default=Path("ml/reports/data_qa.md"))
    a = ap.parse_args(argv)
    t = load(a.src)
    md = report(t)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(md, encoding="utf-8")
    failed = [n for n, ok in checks(t) if not ok]
    print(f"QA report written to {a.out} (measured on synthetic data)")
    print("All sanity checks passed" if not failed else f"FAILED checks: {failed}")


if __name__ == "__main__":
    main()
