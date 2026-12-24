"""Metrics. Alerts flag the top share of ALL payments by score; ties are broken with a fixed seed."""

import numpy as np
from sklearn.metrics import average_precision_score

SEED = 0


def pr_auc(y, score) -> float:
    y = np.asarray(y)
    return float(average_precision_score(y, score)) if 0 < y.sum() < len(y) else float("nan")


def rank_order(score, seed: int = SEED) -> np.ndarray:
    """Indices from highest to lowest score, equal scores in a seeded random order."""
    score = np.asarray(score, dtype=np.float64)
    tiebreak = np.random.default_rng(seed).random(len(score))
    return np.lexsort((tiebreak, -score))


def alert_flags(score, rate: float, seed: int = SEED) -> np.ndarray:
    """Boolean mask of the top `rate` share of payments (at least one)."""
    k = max(1, int(round(rate * len(score))))
    flags = np.zeros(len(score), dtype=bool)
    flags[rank_order(score, seed)[:k]] = True
    return flags


def recall_at(y, score, rate: float, seed: int = SEED) -> float:
    y = np.asarray(y).astype(bool)
    return float(alert_flags(score, rate, seed)[y].mean()) if y.any() else float("nan")


def honest_flagged_for_recall(y, score, target: float = 0.8, seed: int = SEED) -> float:
    """Share of honest payments flagged when flagging from the top until `target` recall is reached."""
    y = np.asarray(y).astype(bool)
    if not y.any() or y.all():
        return float("nan")
    ys = y[rank_order(score, seed)]
    k = int(np.searchsorted(np.cumsum(ys), np.ceil(target * y.sum()))) + 1
    return float((k - ys[:k].sum()) / (~y).sum())


def bootstrap_ci(y, score, groups, n_boot: int = 200, seed: int = SEED) -> dict:
    """95% CIs for PR-AUC and recall at 1%, resampling groups (payers) with replacement."""
    y, score = np.asarray(y), np.asarray(score, dtype=np.float64)
    codes = np.unique(np.asarray(groups), return_inverse=True)[1]
    order = np.argsort(codes, kind="stable")
    members = np.split(order, np.flatnonzero(np.diff(codes[order])) + 1)
    rng = np.random.default_rng(seed)
    aps, recalls = [], []
    for _ in range(n_boot):
        idx = np.concatenate([members[g] for g in rng.integers(0, len(members), len(members))])
        aps.append(pr_auc(y[idx], score[idx]))
        recalls.append(recall_at(y[idx], score[idx], 0.01, seed))

    def ci(v):
        return tuple(float(x) for x in np.nanpercentile(v, [2.5, 97.5]))

    return {"pr_auc": ci(aps), "recall_at_1pct": ci(recalls)}


def recall_at_fpr(y, score, fpr: float, seed: int = SEED) -> float:
    """Recall when flagging from the top until `fpr` of honest payments are flagged (no more)."""
    y = np.asarray(y).astype(bool)
    if not y.any() or y.all():
        return float("nan")
    ys = y[rank_order(score, seed)]
    honest_seen = np.cumsum(~ys)
    k = int(np.searchsorted(honest_seen, np.floor(fpr * (~y).sum()), side="right"))
    return float(ys[:k].sum() / y.sum())
