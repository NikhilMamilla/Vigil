"""Evaluation of the trained model for ml/reports/model.md. Run by python -m vigil_ml.train. Synthetic data only.

The test split (IST days 75+) is scored after the grid and calibration are fixed. It had already been viewed once,
for model v1 (M3), before this revision.
Tiers follow the API (api/app/services/tiering.py): calibrated risk -> tier, capped at model_max_tier,
then raised by rule floors. Reasons follow api/app/services/explain.py: forced codes, then driver codes by
summed positive contribution, filtered by show_if and capped per tier.
"""

import json
import statistics
import subprocess
import sys
import time
from datetime import date, datetime, time as dtime, timedelta
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ..contracts import FEATURE_NAMES, REASON_CODES, TIERS
from ..features import IST, build_features
from ..rules import TIER_ORDER, apply_rules
from ..scorer import MODEL_INPUTS, Scorer
from .baselines import rules_score
from .metrics import SEED, alert_flags, bootstrap_ci, honest_flagged_for_recall, pr_auc, recall_at_fpr
from .reasons import reason_truth

N_BOOT = 200
SEED_FILE = Path(__file__).resolve().parents[3] / "api" / "seed" / "demo_seed.json"
CODE_OF_FEATURE = {f: c["code"] for c in REASON_CODES["codes"] for f in c["features"]}
# Usual payments per demo payer, the same values as the web app's "honest" shortcut (web/src/payment.ts).
USUAL_PAYMENT = {"payer_demo_1": ("payee_grocer_1", 700), "payer_demo_2": ("payee_canteen_1", 85),
                 "payer_demo_3": ("payee_wholesale_1", 5500), "payer_demo_4": ("payee_pharmacy_1", 475),
                 "payer_demo_5": ("payee_metro_1", 500), "payer_demo_6": ("payee_books_1", 195)}
# Model v1 (M3, version xgb-44587f1a0c) test results as published in its report, on the M3 data (before the
# high-value impersonation change), for the side-by-side table. Not recomputed: v1 needed the Isolation Forest.
V1 = {"version": "xgb-44587f1a0c", "test_rows": 179_799, "test_scams": 1_275, "base_rate": 0.00709,
      "shipped": {"pr_auc": 0.914, "ci": (0.902, 0.928), "recall_1pct": 0.9161, "recall_0_5pct": 0.6886,
                  "honest_for_80": 0.0004, "recall_fpr_0_1pct": 0.8400, "recall_fpr_1pct": 0.9506},
      "model_rules": {"pr_auc": 0.910, "ci": (0.897, 0.924), "recall_1pct": 0.9145, "recall_0_5pct": 0.6886,
                      "honest_for_80": 0.0006, "recall_fpr_0_1pct": 0.8361, "recall_fpr_1pct": 0.9498},
      "honest_hold_block": 0.00044, "scam_tiers": {"allow": 0.1843, "nudge": 0.0753, "hold": 0.6651, "block": 0.0753}}
DEMO_DAY = date(2026, 12, 24)  # fixed so the report is reproducible; seed dates are days before this


def tier_of(risk: float, tier_floor: str | None) -> str:
    t = "hold" if risk >= TIERS["hold_min"] else "nudge" if risk >= TIERS["nudge_min"] else "allow"
    t = min(t, TIERS["model_max_tier"], key=TIER_ORDER.index)
    return max(t, tier_floor or "allow", key=TIER_ORDER.index)


def driver_codes(features: list[str], contribs: np.ndarray) -> list[str]:
    totals: dict[str, float] = {}
    for f, c in zip(features, contribs):
        code = CODE_OF_FEATURE.get(f)
        if code and c > 0:
            totals[code] = totals.get(code, 0.0) + float(c)
    return sorted(totals, key=lambda k: (-totals[k], k))


def metric_row(y, score, groups, ci=True) -> dict:
    r = {"pr_auc": pr_auc(y, score), "recall_1pct": float(alert_flags(score, 0.01)[y == 1].mean()),
         "recall_0_5pct": float(alert_flags(score, 0.005)[y == 1].mean()),
         "honest_for_80": honest_flagged_for_recall(y, score, 0.8),
         "recall_fpr_0_1pct": recall_at_fpr(y, score, 0.001), "recall_fpr_1pct": recall_at_fpr(y, score, 0.01)}
    if ci:
        r["ci"] = bootstrap_ci(y, score, groups, N_BOOT, SEED)
    return r


def memory_after_load_mb(model_dir: Path) -> float:
    """Working set of a fresh Python process after importing vigil_ml.scorer and loading the artifacts."""
    code = (
        "import ctypes,sys\nfrom ctypes import wintypes as w\nfrom vigil_ml.scorer import Scorer\n"
        f"Scorer.load(r'{model_dir}')\n"
        "if sys.platform=='win32':\n"
        " class C(ctypes.Structure): _fields_=[('cb',w.DWORD),('f',w.DWORD)]+[(n,ctypes.c_size_t) for n in 'abcdefgh']\n"
        " k=ctypes.windll.kernel32; k.GetCurrentProcess.restype=w.HANDLE\n"
        " k.K32GetProcessMemoryInfo.argtypes=[w.HANDLE,ctypes.c_void_p,w.DWORD]\n"
        " c=C(); c.cb=ctypes.sizeof(c); k.K32GetProcessMemoryInfo(k.GetCurrentProcess(),ctypes.byref(c),c.cb)\n"
        " print(c.b/2**20)\n"
        "else:\n import resource; print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)\n"
    )
    return float(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout)


DEMO_CASES = [("honest repeat", None, None, "pay", 0),  # payee and amount from USUAL_PAYMENT
              ("pull, new payee, 25,000", "payee_new_1", 25000, "pull", 0),
              ("impersonation on a 15 min call, 49,000", "payee_new_1", 49000, "pay", 15),
              ("Quick Refund Desk, 2,000", "payee_mule_1", 2000, "pay", 0),
              ("small new contact on a 5 min call, 300", "payee_new_1", 300, "pay", 5)]


def demo_inputs(cases=DEMO_CASES) -> list[tuple]:
    """(payer_id, case, payment, user_state, payee_state) for each demo payer and case, built like the API does."""
    if not SEED_FILE.is_file():
        return []
    seed = json.loads(SEED_FILE.read_text(encoding="utf-8"))

    def at(days_ago, clock="12:00"):
        return datetime.combine(DEMO_DAY - timedelta(days=days_ago), dtime.fromisoformat(clock), IST)

    payees = {p["payee_id"]: p for p in seed["payees"]}
    out = []
    for u in seed["users"]:
        pays = sorted(((at(d, c), pid, amt) for d, c, pid, amt in u["payments"]), reverse=True)
        ts = datetime.combine(DEMO_DAY, pays[0][0].time(), IST)  # the payer's latest clock time, today
        recent = [p for p in pays if p[0] < ts][:30]
        amounts = sorted(a for _, _, a in recent)
        pos = 0.9 * (len(amounts) - 1)
        lo = int(pos)
        ang = np.array([t.hour + t.minute / 60 for t, _, _ in recent]) * 2 * np.pi / 24
        for name, payee_id, amount, rq, minutes in cases:
            if payee_id is None:
                payee_id, amount = USUAL_PAYMENT[u["payer_id"]]
            user = {"n_payments": len(recent), "median_amount": statistics.median(amounts),
                    "p90_amount": amounts[lo] + (amounts[min(lo + 1, len(amounts) - 1)] - amounts[lo]) * (pos - lo),
                    "usual_hour": float(np.arctan2(np.sin(ang).sum(), np.cos(ang).sum()) * 24 / (2 * np.pi) % 24),
                    "payments_last_hour": sum(1 for t, _, _ in recent if t > ts - timedelta(hours=1)),
                    "has_paid_payee": any(pid == payee_id for _, pid, _ in recent)}
            pe = payees[payee_id]
            reporters = {r["reporter_id"] for r in seed["reports"] if r["payee_id"] == payee_id and 0 < r["days_ago"] <= 30}
            band = pe["risk_band"]
            payee = {"first_seen_ts": None if pe["first_seen_days_ago"] is None else at(pe["first_seen_days_ago"]),
                     "reports_30d": len(reporters), "risk_band": band,
                     "confirmed_scam": len(reporters) >= TIERS["confirmed_scam"]["min_distinct_reports_30d"]
                     or band >= TIERS["confirmed_scam"]["or_risk_band"]}
            payment = {"payer_id": u["payer_id"], "payee_id": payee_id, "amount_inr": amount, "request_type": rq,
                       "timestamp": ts, "active_call": minutes > 0, "call_minutes": float(minutes)}
            out.append((u["payer_id"], name, payment, user, payee))
    return out


def demo_cases(scorer: Scorer) -> list[dict]:
    """Risk, tier, drivers and shown reasons for the demo seed cases. Report only; nothing is tuned."""
    rows = []
    for payer, name, payment, user, payee in demo_inputs():
        f = build_features(payment, user, payee)
        model_risk, drivers = scorer.score(f)
        ruled = apply_rules(f, payee, model_risk)
        risk = min(1.0, ruled.risk)
        tier = tier_of(risk, ruled.tier_floor)
        truth = set(reason_truth(f))
        codes = list(dict.fromkeys([*ruled.forced_reasons,
                                    *driver_codes([d["feature"] for d in drivers], [d["contribution"] for d in drivers])]))
        shown = [c for c in codes if c in truth][: TIERS["max_reasons"][tier]]
        rows.append({"payer": payer, "case": name, "model_risk": model_risk, "risk": risk, "tier": tier,
                     "drivers": drivers[:3], "reasons": shown, "rules": ruled.rule_hits})
    return rows


def report(ctx: dict, info: dict, model_dir: Path, train_seconds: float) -> tuple[str, dict]:
    t0 = time.perf_counter()
    split, y_all = ctx["split"], ctx["y"]
    p, feats, state = ctx["payments"], ctx["features"], ctx["state"]
    tr, te = split == "train", split == "test"
    y = y_all[te]
    groups = p["payer_id"].to_numpy()[te]
    scorer = Scorer.load(str(model_dir))
    x16 = info["x16"]

    logit = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=2000, random_state=SEED))
    logit.fit(x16[tr], y_all[tr])
    contribs = scorer.contributions(x16[te])
    margin = contribs.sum(axis=1)
    raw = 1 / (1 + np.exp(-margin))
    cal = scorer.risk_from_contributions(contribs)
    confirmed = p["payee_confirmed_scam"].to_numpy()[te]
    f_te = feats[te].reset_index(drop=True)
    rows = f_te.to_dict("records")
    ruled = [apply_rules(f, {"confirmed_scam": bool(c)}, r) for f, c, r in zip(rows, confirmed, cal)]
    final = np.array([min(1.0, r.risk) for r in ruled])
    tiers = np.array([tier_of(rk, r.tier_floor) for rk, r in zip(final, ruled)])

    scores = {
        "rules-only": rules_score(f_te, confirmed),
        "amount-only": f_te["amount_ratio_median"].to_numpy(),
        "logistic": logit.predict_proba(x16[te])[:, 1],
        "XGBoost v2 (shipped, uncalibrated)": raw,
        "model + rules (calibrated risk, rule floors)": final,
    }
    table = {name: metric_row(y, s, groups) for name, s in scores.items()}

    # Product view and slices
    honest, scam = y == 0, y == 1
    tier_share = {t: (float((tiers[honest] == t).mean()), float((tiers[scam] == t).mean())) for t in TIER_ORDER}
    hold_block = np.isin(tiers, ["hold", "block"])
    rule_hits = {r["id"]: (int(sum(r["id"] in x.rule_hits for x, h in zip(ruled, honest) if h)),
                           int(sum(r["id"] in x.rule_hits for x, h in zip(ruled, honest) if not h)))
                 for r in TIERS["rules"]}
    flags1 = alert_flags(final, 0.01)
    scen = p["scenario"].to_numpy()[te]
    first = f_te["is_first_payment_to_payee"].to_numpy() == 1
    persona = p["payer_id"].map(ctx["users"].set_index("user_id")["persona"]).to_numpy()[te]
    poor = state["n_payments"].to_numpy()[te] < 5
    slice_masks = {f"scenario={s}": scen == s for s in ("impersonation", "pull_trap", "mule")}
    slice_masks["compromised-contact scams (payee paid before)"] = scam & ~first
    slice_masks["other scams (first payment to payee)"] = scam & first
    for pe in sorted(set(persona)):
        slice_masks[f"persona={pe}"] = persona == pe
    slice_masks["history-poor (<5 earlier payments)"] = poor
    slice_masks["history >= 5 earlier payments"] = ~poor
    slice_rows = []
    for name, m in slice_masks.items():
        scam_only = not honest[m].any()
        mm = (m | honest) if scam_only else m  # scam-only slices are scored against all honest payments
        slice_rows.append({"slice": name, "rows": int(m.sum()), "scams": int(scam[m].sum()),
                           "pr_auc": pr_auc(y[mm], final[mm]),
                           "recall_1pct": float(flags1[scam & m].mean()) if (scam & m).any() else float("nan"),
                           "hold_block": float(hold_block[scam & m].mean()) if (scam & m).any() else float("nan"),
                           "honest_hold_block": float(hold_block[honest & m].mean()) if (honest & m).any() else float("nan")})

    # Calibration on test (model risk before rules)
    bins = [0, 0.01, 0.05, 0.1, 0.3, 0.6, 0.9, 1.0000001]
    which = np.digitize(cal, bins) - 1
    cal_rows = [{"bin": f"{bins[i]:.2f}-{min(bins[i + 1], 1):.2f}", "n": int((which == i).sum()),
                 "scams": int(y[which == i].sum()), "pred": float(cal[which == i].mean()),
                 "obs": float(y[which == i].mean())} for i in range(len(bins) - 1) if (which == i).any()]
    brier = {"calibrated": float(brier_score_loss(y, cal)), "uncalibrated": float(brier_score_loss(y, raw))}

    # Reason check: test scams at hold/block, top 3 driver codes vs show_if truth
    hits, checked = 0, 0
    for i in np.flatnonzero(scam & hold_block):
        top = driver_codes(MODEL_INPUTS, contribs[i, :-1])[:3]
        checked += 1
        hits += bool(set(top) & set(reason_truth(rows[i])))
    reason_share = hits / checked if checked else float("nan")

    demo = demo_cases(scorer)
    sample = [dict(r) for r in f_te.sample(1000, random_state=SEED).to_dict("records")]
    times = []
    for f in sample:
        s = time.perf_counter()
        scorer.score(f)
        times.append((time.perf_counter() - s) * 1000)
    lat = {"p50_ms": float(np.percentile(times, 50)), "p95_ms": float(np.percentile(times, 95))}
    mem = memory_after_load_mb(model_dir.resolve())
    size_mb = sum(f.stat().st_size for f in model_dir.iterdir() if f.is_file()) / 2**20
    eval_seconds = time.perf_counter() - t0

    # ---- render ----
    def f3(x):
        return "n/a" if np.isnan(x) else f"{x:.3f}"

    def pc(x):
        return "n/a" if np.isnan(x) else f"{x:.2%}"

    sizes = {n: (int((split == n).sum()), int(y_all[split == n].sum())) for n in ("train", "early_stop", "calibration", "test")}
    out = ["# Risk model (measured on synthetic data)", "",
           "All figures are measured on synthetic data from `vigil_ml.generator`; they say nothing about real payments.", "",
           f"Model version `{info['version']}`. Split by IST day: train 0-59, early stopping 60-66, calibration 67-74,",
           "test 75 onward. The test split had already been viewed once, for model v1 (M3), before this revision;",
           "the v2 values were fixed by the task before any v2 result was seen and were not tuned afterwards.", "",
           "| split | rows | scams | base rate |", "|---|---|---|---|"]
    out += [f"| {n} | {r:,} | {k:,} | {k / r:.3%} |" for n, (r, k) in sizes.items()]
    out += ["", "## Grid (XGBoost with monotone constraints, early stopping on days 60-66)", "",
            "PR-AUC is average precision on days 60-66 at the early-stopped round. The best one is shipped.", "",
            "| max_depth | learning_rate | min_child_weight | rounds | PR-AUC days 60-66 |", "|---|---|---|---|---|"]
    for r in info["grid"]:
        mark = " (chosen)" if r == info["chosen"] else ""
        out.append(f"| {r['max_depth']} | {r['learning_rate']} | {r['min_child_weight']} | {r['rounds']} | {r['pr_auc']:.4f}{mark} |")
    out += ["", "## Calibration choice (days 67-74, 2 payer-grouped folds)", "",
            "| method | mean Brier |", "|---|---|"]
    out += [f"| {k} | {v:.6f} |" for k, v in info["briers"].items()]
    out += ["", f"Chosen: **{info['calibration']}**.", "",
            f"## Test results (base rate {y.mean():.3%}, {len(y):,} payments, {int(y.sum()):,} scams)", "",
            f"Alerts flag the top share of all test payments. 95% CIs: {N_BOOT} bootstrap resamples by payer.",
            "Recall at FPR flags from the top until that share of honest payments is flagged.", "",
            "| model | PR-AUC [95% CI] | recall at 1% alerts [95% CI] | recall at 0.5% alerts | honest flagged for 80% recall | recall at 0.1% FPR | recall at 1% FPR |",
            "|---|---|---|---|---|---|---|"]
    for name, r in table.items():
        out.append(f"| {name} | {f3(r['pr_auc'])} [{r['ci']['pr_auc'][0]:.3f}, {r['ci']['pr_auc'][1]:.3f}] | "
                   f"{pc(r['recall_1pct'])} [{r['ci']['recall_at_1pct'][0]:.2%}, {r['ci']['recall_at_1pct'][1]:.2%}] | "
                   f"{pc(r['recall_0_5pct'])} | {pc(r['honest_for_80'])} | {pc(r['recall_fpr_0_1pct'])} | {pc(r['recall_fpr_1pct'])} |")
    out += ["", "## Model v1 vs v2 (test split)", "",
            f"v1 (`{V1['version']}`, M3) was measured on the M3 data; v2 on the regenerated data with high-value",
            "impersonation scams. The test splits differ, so the columns are not a like-for-like comparison.", "",
            "| metric | v1 shipped | v2 shipped | v1 model + rules | v2 model + rules |", "|---|---|---|---|---|",
            f"| test rows / scams | {V1['test_rows']:,} / {V1['test_scams']:,} | {len(y):,} / {int(y.sum()):,} | | |",
            f"| base rate | {V1['base_rate']:.3%} | {y.mean():.3%} | | |"]
    v2s, v2r = table["XGBoost v2 (shipped, uncalibrated)"], table["model + rules (calibrated risk, rule floors)"]
    for key, label, fmt in (("pr_auc", "PR-AUC", f3), ("recall_1pct", "recall at 1% alerts", pc),
                            ("recall_0_5pct", "recall at 0.5% alerts", pc), ("honest_for_80", "honest flagged for 80% recall", pc),
                            ("recall_fpr_0_1pct", "recall at 0.1% FPR", pc), ("recall_fpr_1pct", "recall at 1% FPR", pc)):
        out.append(f"| {label} | {fmt(V1['shipped'][key])} | {fmt(v2s[key])} | {fmt(V1['model_rules'][key])} | {fmt(v2r[key])} |")
    out += ["", "Isolation Forest (removed in v2): in v1, PR-AUC on test was 0.914 with its anomaly_score and 0.910",
            "without it (95% CIs overlapping), so it added nothing measurable and is no longer part of the model."]
    hb = tier_share["hold"][0] + tier_share["block"][0]
    out += ["", "## Product view (contracts/tiers.json thresholds on calibrated risk, plus rules)", "",
            "| tier | share of honest payments | share of scams |", "|---|---|---|"]
    out += [f"| {t} | {h:.3%} | {s:.2%} |" for t, (h, s) in tier_share.items()]
    out += ["", f"Honest payments at hold or block: {hb:.3%} (target at most 1%: {'met' if hb <= 0.01 else 'NOT met'}). "
            f"Thresholds were not changed. v1 had {V1['honest_hold_block']:.3%} honest at hold or block.",
            "", "Rule hits on test (all rules in contracts/tiers.json):", "",
            "| rule | honest payments | scams |", "|---|---|---|"]
    out += [f"| {rid} | {h:,} | {k:,} |" for rid, (h, k) in rule_hits.items()]
    out += ["", "v1 scam tiers (M3 data): " + ", ".join(f"{t} {v:.2%}" for t, v in V1["scam_tiers"].items()) + "."]
    out += ["", "## Slices (model + rules)", "",
            "Scam-only slices are scored against all honest test payments. Recall uses the split-wide 1% alert set.",
            f"The history-poor slice is tiny ({int(poor.sum())} rows, {int(scam[poor].sum())} scams): read it as anecdotal.", "",
            "| slice | rows | scams | PR-AUC | recall at 1% alerts | scams at hold/block | honest at hold/block |",
            "|---|---|---|---|---|---|---|"]
    out += [f"| {r['slice']} | {r['rows']:,} | {r['scams']:,} | {f3(r['pr_auc'])} | {pc(r['recall_1pct'])} | "
            f"{pc(r['hold_block'])} | {pc(r['honest_hold_block'])} |" for r in slice_rows]
    out += ["", "## Calibration on test (model risk before rules)", "",
            "| risk bin | payments | scams | mean predicted | observed |", "|---|---|---|---|---|"]
    out += [f"| {r['bin']} | {r['n']:,} | {r['scams']:,} | {r['pred']:.4f} | {r['obs']:.4f} |" for r in cal_rows]
    out += ["", f"Brier score on test: calibrated {brier['calibrated']:.6f}, uncalibrated {brier['uncalibrated']:.6f}."]
    out += ["", "## Reason check", "",
            f"Test scams at hold or block: {checked:,}. Share where at least one of the top 3 driver reason codes also",
            f"holds under `eval.reasons.reason_truth`: **{reason_share:.2%}**."]
    out += ["", "## Demo check (api/seed/demo_seed.json, report only, nothing tuned)", ""]
    if demo:
        out += [f"Each payer scored on {DEMO_DAY.isoformat()} at their latest usual clock time. The honest case is the web",
                "app's usual payment for that payer. Reasons are what the API would show (show_if, tier cap).", "",
                "| payer | case | model risk | final risk | tier | rules | reasons shown | top 3 drivers |",
                "|---|---|---|---|---|---|---|---|"]
        for d in demo:
            drv = ", ".join(f"{x['feature']} {x['contribution']:.2f}" for x in d["drivers"]) or "none"
            out.append(f"| {d['payer']} | {d['case']} | {d['model_risk']:.3f} | {d['risk']:.3f} | {d['tier']} | "
                       f"{', '.join(d['rules']) or '-'} | {', '.join(d['reasons']) or '-'} | {drv} |")
    else:
        out.append(f"Skipped: {SEED_FILE} not found.")
    out += ["", "## Serving", "",
            f"- Scorer.score latency over 1,000 calls: p50 {lat['p50_ms']:.2f} ms, p95 {lat['p95_ms']:.2f} ms",
            f"- Memory of a fresh process after loading the scorer: {mem:,.0f} MB",
            f"- Artifact size: {size_mb:.2f} MB",
            f"- Training {train_seconds:.0f} s, evaluation {eval_seconds:.0f} s", ""]

    metrics = {"source": "synthetic", "test_rows": int(len(y)), "test_scams": int(y.sum()),
               "test_base_rate": float(y.mean()),
               "test_pr_auc": table["XGBoost v2 (shipped, uncalibrated)"]["pr_auc"],
               "test_pr_auc_model_plus_rules": table["model + rules (calibrated risk, rule floors)"]["pr_auc"],
               "test_recall_at_1pct_alerts": table["model + rules (calibrated risk, rule floors)"]["recall_1pct"],
               "test_brier_calibrated": brier["calibrated"],
               "test_honest_hold_or_block": hb, "reason_check": reason_share}
    return "\n".join(out), metrics


