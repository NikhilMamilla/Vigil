# api

Owner: Nikhil. FastAPI service for [contract v1.4](../docs/API_CONTRACT.md).

## What is STUB
[app/scoring/stub.py](app/scoring/stub.py) is a **STUB**: a feature builder, rules and an additive score with hand-picked weights. It is not a trained model and its scores mean nothing beyond the demo. It runs only with `VIGIL_SCORER=stub`, for work that does not need the model, and `GET /v1/health` then returns `"scorer": "stub"`.

With `VIGIL_SCORER=ml` (the default, and what is deployed) the API uses the trained model, features and rules from `ml/vigil_ml`. The model was trained and measured on synthetic data.

Everything else (state, reasons, tiers, feedback, dashboard, demo data) is real code running on synthetic data.

## Run (Windows, PowerShell)

```powershell
cd api
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
$env:VIGIL_SCORER = "ml"
$env:PYTHONPATH = "..\ml"
.venv\Scripts\python -m uvicorn app.main:create_app --factory --port 8000
```

Open http://localhost:8000/docs. The database is created and seeded on first start. For the STUB scorer, set `VIGIL_SCORER` to `stub`.

## Test

```powershell
cd api
.venv\Scripts\python -m pytest
```

## Environment
Read from the environment, then from `.env` in the repository root (copy `.env.example`).

| Variable | Default | Meaning |
|----------|---------|---------|
| `VIGIL_SCORER` | `ml` | `ml` or `stub`. With `ml`, startup fails, naming the file, if `vigil_ml` or any of its artifacts is missing. |
| `VIGIL_MODEL_DIR` | `ml/artifacts` | Model files and `population.json`. Relative paths start at the repository root. |
| `VIGIL_DB_URL` | `sqlite:///./vigil.db` | Database. |
| `VIGIL_ALLOWED_ORIGINS` | none | Comma-separated CORS origins. |

## Docker
Build from the repository root, because the image needs `contracts/` and `ml/`:

```powershell
docker build -f api/Dockerfile -t vigil-api .
docker run --rm -p 8000:8000 vigil-api
```

The image installs `xgboost-cpu` in place of `xgboost`, at the version pinned in `ml/requirements-serve.txt`: the same release without the GPU libraries.

## Notes
- State is built as of the request `timestamp`; reports and cancellations are stamped with server time.
- Seed dates are relative to the day of the reset. The mule payee's reports age out after 30 days, so call `POST /v1/demo/reset` before a demo.
- The dashboard window uses the payment `timestamp`.
- No authentication. Do not expose this service with real data.
