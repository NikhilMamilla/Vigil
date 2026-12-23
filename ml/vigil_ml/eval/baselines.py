"""python -m vigil_ml.eval.baselines --data ml/data/raw --out ml/reports/baselines.md

Three baselines fit or defined on the train split, evaluated on validation and test. Synthetic data only.
  rules-only    score = rule risk floor from apply_rules (0 when no rule fires)
  amount-only   score = amount_ratio_median
  logistic      logistic regression on the 16 features (standardised, class_weight balanced, seed 0)
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ..contracts import FEATURE_NAMES
from ..features import build_features_frame
from ..population import compute_population
from ..rules import apply_rules
from .metrics import SEED, alert_flags, bootstrap_ci, honest_flagged_for_recall, pr_auc
from .split import split_labels

N_BOOT = 200


def peak_memory_mb() -> float:
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes as w

        class Counters(ctypes.Structure):
            _fields_ = [("cb", w.DWORD), ("faults", w.DWORD)] + [(n, ctypes.c_size_t) for n in "abcdefgh"]

        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = w.HANDLE
        k.K32GetProcessMemoryInfo.argtypes = [w.HANDLE, ctypes.c_void_p, w.DWORD]
        c = Counters()
        c.cb = ctypes.sizeof(c)
        k.K32GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(c), c.cb)
        return c.a / 2**20  # PeakWorkingSetSize
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (2**20 if sys.platform == "darwin" else 2**10)


def rules_score(features: pd.DataFrame, confirmed: np.ndarray) -> np.ndarray:
    rows = features.to_dict("records")
    return np.array([apply_rules(f, {"confirmed_scam": bool(c)}, 0.0).risk for f, c in zip(rows, confirmed)])


def slices(df: pd.DataFrame) -> dict[str, np.ndarray]:
    honest = df["label_fraud"].to_numpy() == 0
    scam = ~honest
    out = {}
    for s in ("impersonation", "pull_trap", "mule"):
        out[f"scenario={s} (+ all honest)"] = honest | (df["scenario"].to_numpy() == s)
    for p in sorted(df["persona"].unique()):
        out[f"persona={p}"] = df["persona"].to_numpy() == p
    poor = df["n_payments"].to_numpy() < 5
    out["history-poor (<5 earlier payments)"] = poor
    out["history >= 5 earlier payments"] = ~poor
    conf = df["payee_confirmed_scam"].to_numpy()
    out["scams to confirmed-scam payees (+ all honest)"] = honest | (scam & conf)
    out["scams to other payees (+ all honest)"] = honest | (scam & ~conf)
    return out


def evaluate(df: pd.DataFrame, score: np.ndarray, ci: bool) -> tuple[dict, list[dict]]:
    y = df["label_fraud"].to_numpy()
    flags = {r: alert_flags(score, r, SEED) for r in (0.01, 0.005)}  # global alerts over the whole split

    def row(mask):
        ys, scam = y[mask], (y == 1) & mask
        return {
            "rows": int(mask.sum()), "scams": int(ys.sum()),
            "pr_auc": pr_auc(ys, score[mask]),
            "recall_1pct": float(flags[0.01][scam].mean()) if scam.any() else float("nan"),
            "recall_0_5pct": float(flags[0.005][scam].mean()) if scam.any() else float("nan"),
            "honest_for_80": honest_flagged_for_recall(ys, score[mask], 0.8, SEED),
        }

    overall = row(np.ones(len(df), dtype=bool))
    if ci:
        overall["ci"] = bootstrap_ci(y, score, df["payer_id"].to_numpy(), N_BOOT, SEED)
    per_slice = [{"slice": name, **row(m)} for name, m in slices(df).items()]
    return overall, per_slice


def _f(x: float) -> str:
    return "n/a" if np.isnan(x) else f"{x:.3f}"


def _p(x: float) -> str:
    return "n/a" if np.isnan(x) else f"{x:.2%}"


def single_feature_table(feats: pd.DataFrame, y: np.ndarray) -> list[dict]:
    """Test PR-AUC of each feature alone as the score, using the feature or its negative, whichever is higher."""
    rows = []
    for name in FEATURE_NAMES:
        up, down = pr_auc(y, feats[name].to_numpy()), pr_auc(y, -feats[name].to_numpy())
        rows.append({"feature": name, "pr_auc": max(up, down), "direction": "feature" if up >= down else "negative"})
    return sorted(rows, key=lambda r: -r["pr_auc"])


def render(results: dict, sizes: dict, seconds: float, extra: dict | None = None) -> str:
    out = ["# Baselines (measured on synthetic data)", "",
           "All figures are measured on synthetic data from `vigil_ml.generator`; they say nothing about real payments.", "",
           "Split by IST calendar day: train days 0-59, validation 60-74, test 75 onward. Baselines are fit or",
           "defined on train only. Alerts flag the top share of all payments in the split by score (ties broken",
           f"with seed {SEED}). 95% CIs: {N_BOOT} bootstrap resamples by payer, test split only.", "",
           "| split | rows | scams |", "|---|---|---|"]
    out += [f"| {s} | {n:,} | {k:,} |" for s, (n, k) in sizes.items()]
    max_ap = max(o["pr_auc"] for split in results.values() for o, _ in split.values())
    if max_ap > 0.95:
        out += ["", "## DATA WARNING", "",
                f"A baseline reaches PR-AUC {max_ap:.3f} (> 0.95). The generator may be too easy to separate;",
                "treat model results on this data with suspicion. The data was not tuned to change this."]
    if extra:
        logit_test = results["test"]["logistic"][0]["pr_auc"]
        top = extra["single"][:3]
        out += ["", "## Summary", "",
                f"Logistic PR-AUC on test is {logit_test:.3f}, which is {'still above' if logit_test > 0.95 else 'not above'} 0.95. "
                "The most suspicious single features (highest PR-AUC alone on test) are "
                + ", ".join(f"`{r['feature']}` ({r['pr_auc']:.3f})" for r in top) + ".",
                "", "## History-poor slice (fewer than 5 earlier payments)", "",
                "| split | rows | scams |", "|---|---|---|"]
        out += [f"| {s} | {n:,} | {k:,} |" for s, (n, k) in extra["history_poor"].items()]
        out += ["", "## Single-feature PR-AUC, test split", "",
                "Each feature alone as the score; `negative` means the negated feature scored higher and is shown.", "",
                "| feature | PR-AUC | direction |", "|---|---|---|"]
        out += [f"| {r['feature']} | {r['pr_auc']:.3f} | {r['direction']} |" for r in extra["single"]]
    for split, by_model in results.items():
        out += ["", f"## Overall, {split} split", "",
                "| baseline | PR-AUC | recall at 1% alerts | recall at 0.5% alerts | honest flagged for 80% recall |",
                "|---|---|---|---|---|"]
        for name, (o, _) in by_model.items():
            ap, r1 = _f(o["pr_auc"]), _p(o["recall_1pct"])
            if "ci" in o:
                ap += " [{:.3f}, {:.3f}]".format(*o["ci"]["pr_auc"])
                r1 += " [{:.2%}, {:.2%}]".format(*o["ci"]["recall_at_1pct"])
            out.append(f"| {name} | {ap} | {r1} | {_p(o['recall_0_5pct'])} | {_p(o['honest_for_80'])} |")
        out += ["", f"## Slices, {split} split", "",
                "Recall uses the split-wide alert set; PR-AUC and honest-for-80% are computed within the slice.", "",
                "| baseline | slice | rows | scams | PR-AUC | recall at 1% | recall at 0.5% | honest flagged for 80% recall |",
                "|---|---|---|---|---|---|---|---|"]
        for name, (_, rows) in by_model.items():
            for r in rows:
                out.append(f"| {name} | {r['slice']} | {r['rows']:,} | {r['scams']:,} | {_f(r['pr_auc'])} | "
                           f"{_p(r['recall_1pct'])} | {_p(r['recall_0_5pct'])} | {_p(r['honest_for_80'])} |")
    out += ["", f"Run time: {seconds:.0f} s.", ""]
    return "\n".join(out)


def run(data: Path) -> tuple[dict, dict, dict]:
    p = pd.read_parquet(data / "payments.parquet")
    users = pd.read_parquet(data / "users.parquet", columns=["user_id", "persona"])
    pop = compute_population(p)
    feats, state = build_features_frame(p, population=pop, return_state=True)
    df = pd.concat([p[["payer_id", "label_fraud", "scenario", "payee_confirmed_scam", "timestamp"]], state[["n_payments"]]], axis=1)
    df["persona"] = df["payer_id"].map(users.set_index("user_id")["persona"])
    split = split_labels(p["timestamp"])

    train = split == "train"
    logit = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=2000, random_state=SEED))
    logit.fit(feats.loc[train, FEATURE_NAMES].to_numpy(), df.loc[train, "label_fraud"].to_numpy())

    results, sizes, poor = {}, {}, {}
    for name in ("valid", "test"):
        m = split == name
        part, f = df[m].reset_index(drop=True), feats[m].reset_index(drop=True)
        sizes[name] = (len(part), int(part["label_fraud"].sum()))
        hp = part["n_payments"] < 5
        poor["validation" if name == "valid" else "test"] = (int(hp.sum()), int(part.loc[hp, "label_fraud"].sum()))
        scores = {
            "rules-only": rules_score(f, part["payee_confirmed_scam"].to_numpy()),
            "amount-only": f["amount_ratio_median"].to_numpy(),
            "logistic": logit.predict_proba(f[FEATURE_NAMES].to_numpy())[:, 1],
        }
        results["validation" if name == "valid" else "test"] = {
            b: evaluate(part, s, ci=(name == "test")) for b, s in scores.items()
        }
    sizes = {"train": (int(train.sum()), int(df.loc[train, "label_fraud"].sum())),
             "validation": sizes["valid"], "test": sizes["test"]}
    test = split == "test"
    extra = {"history_poor": poor,
             "single": single_feature_table(feats[test].reset_index(drop=True), df.loc[test, "label_fraud"].to_numpy())}
    return results, sizes, extra


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m vigil_ml.eval.baselines")
    ap.add_argument("--data", type=Path, default=Path("ml/data/raw"))
    ap.add_argument("--out", type=Path, default=Path("ml/reports/baselines.md"))
    a = ap.parse_args(argv)
    t0 = time.perf_counter()
    results, sizes, extra = run(a.data)
    seconds = time.perf_counter() - t0
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(render(results, sizes, seconds, extra), encoding="utf-8")
    print(f"Baselines written to {a.out} (measured on synthetic data)")
    for split, by_model in results.items():
        for name, (o, _) in by_model.items():
            print(f"  {split:10s} {name:12s} PR-AUC {_f(o['pr_auc'])}  recall@1% {_p(o['recall_1pct'])}")
    print(f"  history-poor rows/scams: {extra['history_poor']}")
    print(f"  elapsed: {seconds:.1f} s, peak memory: {peak_memory_mb():,.0f} MB")


if __name__ == "__main__":
    main()
