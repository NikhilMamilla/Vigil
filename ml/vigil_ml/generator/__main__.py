import argparse
import time
from pathlib import Path

from .build import generate, write
from .config import Config


def main(argv=None) -> None:
    d = Config()
    ap = argparse.ArgumentParser(prog="python -m vigil_ml.generator", description="Generate synthetic UPI payments.")
    ap.add_argument("--users", type=int, default=d.users)
    ap.add_argument("--days", type=int, default=d.days)
    ap.add_argument("--seed", type=int, default=d.seed)
    ap.add_argument("--scam-rate", type=float, default=d.scam_rate)
    ap.add_argument("--start-date", default=d.start_date)
    ap.add_argument("--out", type=Path, default=Path("ml/data/raw"))
    a = ap.parse_args(argv)
    if a.users < 1 or a.days < 1 or not 0 < a.scam_rate < 1:
        ap.error("users and days must be >= 1 and scam-rate must be between 0 and 1")

    t0 = time.perf_counter()
    cfg = Config(users=a.users, days=a.days, seed=a.seed, scam_rate=a.scam_rate, start_date=a.start_date)
    tables = generate(cfg)
    write(tables, a.out)
    p = tables["payments"]
    print("Synthetic data written to", a.out)
    for name, df in tables.items():
        print(f"  {name}: {len(df):,} rows")
    print(f"  fraud rows: {int(p['label_fraud'].sum()):,} ({p['label_fraud'].mean():.4%})")
    for s, c in p.loc[p["label_fraud"] == 1, "scenario"].value_counts().items():
        print(f"    {s}: {c:,}")
    print(f"  elapsed: {time.perf_counter() - t0:.1f} s")


if __name__ == "__main__":
    main()
