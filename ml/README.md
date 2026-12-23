# ml

Owner: Mukundh. The interface this package must expose is in [docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md).

Implemented so far: the synthetic payment-data generator (`vigil_ml.generator`). Features, rules and the scorer are not implemented yet. All data is synthetic.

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

## Tests

```
cd ml
python -m pytest -q
```
