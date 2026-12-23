"""python -m vigil_ml.population --in ml/data/raw --out ml/artifacts/population.json

Population fallback stats from the TRAIN split only: median and p90 (linear) of all train payment
amounts, and the circular mean of their IST hours (hour + minute / 60). Synthetic data only.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .eval.split import split_labels
from .features import DAY, IST_OFFSET, circular_mean_hour, to_epoch


def compute_population(payments: pd.DataFrame) -> dict:
    train = payments[split_labels(payments["timestamp"]) == "train"]
    local = (to_epoch(train["timestamp"]) + IST_OFFSET) % DAY
    amounts = train["amount_inr"].to_numpy(dtype=np.float64)
    return {
        "median_amount": float(np.median(amounts)),
        "p90_amount": float(np.percentile(amounts, 90, method="linear")),
        "usual_hour": circular_mean_hour(local // 3600 + (local % 3600) // 60 / 60),
        "meta": {"source": "synthetic", "split": "train (days 0-59)", "rows": int(len(train))},
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m vigil_ml.population")
    ap.add_argument("--in", dest="src", type=Path, default=Path("ml/data/raw"))
    ap.add_argument("--out", type=Path, default=Path("ml/artifacts/population.json"))
    a = ap.parse_args(argv)
    pop = compute_population(pd.read_parquet(a.src / "payments.parquet", columns=["timestamp", "amount_inr"]))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(pop, indent=2) + "\n", encoding="utf-8")
    print(f"population.json written to {a.out} (measured on synthetic data)")
    print(json.dumps(pop, indent=2))


if __name__ == "__main__":
    main()
