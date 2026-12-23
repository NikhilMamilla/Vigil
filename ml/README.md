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

Point-in-time rule: `payee_reports_30d`, `payee_risk_band` and `payee_confirmed_scam` on a payment use only report events strictly earlier than that payment, counting distinct reporters in the previous 30 days.

## Tests

```
cd ml
python -m pytest -q
```
