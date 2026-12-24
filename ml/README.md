# ml

Owner: Mukundh. The interface this package must expose is in [docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md).

Implemented so far: the synthetic payment-data generator (`vigil_ml.generator`), the feature builder (`vigil_ml.features`), the hard rules (`vigil_ml.rules`), population stats (`vigil_ml.population`) the evaluation harness with baselines (`vigil_ml.eval`), and the trained risk model with its serving scorer (`vigil_ml.train`, `vigil_ml.scorer`). All data is synthetic.

## Setup (Windows, Python 3.11)

```
py -3.11 -m venv ml\.venv
ml\.venv\Scripts\activate
pip install -r ml\requirements.txt
pip install -e ml
```

## Generate data and the QA report

```
python -m vigil_ml.generator --users 3000 --days 90 --seed 42 --scam-rate 0.005 --out ml/data/raw
python -m vigil_ml.generator.qa --in ml/data/raw --out ml/reports/data_qa.md
```

Output (gitignored) in `ml/data/raw/`: `payments.parquet`, `users.parquet`, `payees.parquet`, `report_events.parquet`. A fixed seed gives byte-identical files. The QA report ([reports/data_qa.md](reports/data_qa.md)) is committed; its figures are measured on synthetic data.

## Overlap parameters

Fixed values in `vigil_ml/generator/config.py` that keep honest and scam payments from separating trivially:

| Config field | Value | Effect |
|---|---|---|
| `compromised_contact_share` | 0.15 | share of scams (taken equally from impersonation and pull_trap) paid to a person the victim had already paid at least twice |
| `honest_long_call_share` | 0.25 | honest on-call payments with a 20 to 60 minute call (others 1 to 20) |
| `scam_prior_report_prob` | 0.35 | chance a new non-mule scam payee has earlier reports from other users |
| `honest_reported_payee_share` | 0.015 | honest person payees with one earlier report |
| `honest_second_report_share` | 0.15 | of those, share with a second report from a different user (never 3) |
| `honest_new_payee_large_boost` | 3.0 | large-amount weight multiplier on honest first-time payments |
| `late_joiner_share` | 0.15 | users who join on a random day between 0 and days - 10 (`join_day` in users.parquet) |
| `honest_young_person_share` | 0.12 | honest new person payees with a 1 to 30 day old account |
| `scam_old_payee_share` | 0.30 | impersonation and pull_trap payees with a 30 to 400 day old account |
| `honest_risk_band2_rate` | 0.003 | honest payees with risk band 2; honest band 3 is never drawn |
| `impersonation_high_value_share` | 0.25 | non-compromised impersonation scams with a log-uniform 25,000 to 100,000 INR amount, overriding the other amount rules |

## Columns

`payments.parquet`, one row per payment, sorted by `timestamp`:

| Column | Meaning | Role |
|---|---|---|
| `payment_id` | `pay_` + 8 digits | id |
| `timestamp` | ISO-8601 with `+05:30` | input |
| `payer_id` | `u_` + 8 hex | input |
| `payee_id` | `p_` + 12 hex | input |
| `amount_inr` | amount in INR | input |
| `request_type` | `pay`, `pull`, `link` or `qr` | input |
| `active_call` | payer on a call | input |
| `call_minutes` | minutes on the call, 0 if none | input |
| `payee_created_ts` | payee account creation time (used as `first_seen_ts`) | input |
| `payee_reports_30d` | distinct reporters in the 30 days before the payment | input |
| `payee_risk_band` | 0 to 3, as of payment time | input |
| `payee_confirmed_scam` | 3+ distinct reporters in 30 days, or band 3 | **diagnostic: rules only, never a model input** |
| `label_fraud` | 1 for scam payments | **label: never a model input** |
| `scenario` | `honest`, `impersonation`, `pull_trap` or `mule` | **diagnostic: never a model input** |
| `true_drivers` | reason codes that hold on a scam row | **diagnostic: never a model input** |

Point-in-time rule: `payee_reports_30d`, `payee_risk_band` and `payee_confirmed_scam` on a payment use only report events strictly earlier than that payment, counting distinct reporters in the previous 30 days.

## Features, rules and baselines

```
python -m vigil_ml.population --in ml/data/raw --out ml/artifacts/population.json
python -m vigil_ml.eval.baselines --data ml/data/raw --out ml/reports/baselines.md
```

- `features.build_features(payment, user_state, payee_state)` returns the 16 features of `contracts/features.json` for one payment; `features.build_features_frame(payments)` does the same for a whole frame, point-in-time, for training. A parity test keeps the two identical.
- `rules.apply_rules(features, payee_state, risk)` applies the two rules of `contracts/tiers.json`; rules only raise risk.
- `population.json` (committed, in `ml/artifacts/`) holds the train-split fallback stats used for payers with fewer than 5 payments. The feature builder reads it from `VIGIL_MODEL_DIR` (default `ml/artifacts`) and fails if it is missing.
- Split: days 0-59 train, 60-74 validation, 75 onward test, by IST calendar day. [reports/baselines.md](reports/baselines.md) has the baseline metrics, measured on synthetic data.

## Risk model and scorer

```
python -m vigil_ml.train --data ml/data/raw --out ml/artifacts --report ml/reports/model.md
```

- Splits by IST day: train 0-59, early stopping 60-66, calibration 67-74, test 75 onward (already viewed once, for v1, before v2 was scored on it).
- XGBoost is trained on the 16 contract features with monotone constraints (`train.MONOTONE`: risk never falls as amount, call, first-payment, report, band, hour-deviation, pull or link signals rise, and never rises with payee age; `req_qr` and `payments_last_hour` are free), a 12-config grid and early stopping on PR-AUC; isotonic or Platt calibration is chosen by Brier score. v2 dropped the Isolation Forest: its `anomaly_score` added nothing measurable in v1.
- `scorer.Scorer.load(dir).score(features)` returns `(risk, drivers)`: calibrated risk before rules, and XGBoost's exact TreeSHAP contributions (positive only, largest first). Loading fails, naming the file, if any artifact is missing.
- Committed artifacts in `ml/artifacts/`: `model.json` (XGBoost), `calibrator.json`, `population.json`, `meta.json`. `model.json` depends on the exact numpy and xgboost versions pinned in `requirements.txt`; `requirements-serve.txt` lists what serving needs (no scikit-learn).
- [reports/model.md](reports/model.md) has the test metrics, product view, slices, calibration, reason check, demo check and latency, measured on synthetic data.

## Tests

```
cd ml
python -m pytest -q
```
