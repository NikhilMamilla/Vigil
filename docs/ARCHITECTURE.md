# Architecture

Contract v1.3. `api/` serves the trained model from `ml/` (measured on synthetic data), and `web/` has the demo payment app and dashboard. A STUB scorer remains in `api/` for development without the model.

## Parts
1. **Demo app** (`web/`): a mock UPI payment screen that asks for a score before the PIN step, plus a dashboard.
2. **Risk engine** (`ml/`, served by `api/`): feature building, hard rules and the model scorer.
3. **Explanation layer** (`api/`): maps model drivers to reason codes and fills the templates.
4. **Data and ops** (`api/`): SQLite store for payers, payees, payments and feedback; seed data; dashboard queries. All data is synthetic.

## Flow
1. The app sends `POST /v1/score` before asking for the PIN.
2. The API loads user and payee state and calls `build_features`.
3. The API calls `Scorer.score`, then `apply_rules` on the resulting risk.
4. The tier is the higher of the risk threshold tier and the rule floor. A model score alone never goes above `hold`; only the confirmed-scam rule produces `block`. A rule's risk floor raises the returned risk to max(model risk, floor): 0.90 for the block rule, 0.60 for the two hold rules (a pull or link request, or an active call, each with a first payment of INR 10,000 or more to a payee).
5. Reasons are the rules' forced reasons first, then codes from the model drivers. Each must pass its `show_if`; duplicates are dropped and the list is capped by `max_reasons` for the tier.
6. The app shows the result. Feedback (`cancelled`, `continued`, `reported`) updates the state.

## Ownership

| Path | Owner |
|------|-------|
| `ml/` | Mukundh |
| `api/`, `web/` | Nikhil |
| `contracts/`, `docs/` | Shared |

## Interface between ml and api

```
payment     {payer_id, payee_id, amount_inr, request_type, timestamp (tz-aware), active_call, call_minutes}
user_state  {n_payments, median_amount, p90_amount, usual_hour, payments_last_hour, has_paid_payee}
payee_state {first_seen_ts or None, reports_30d, risk_band, confirmed_scam}
RuleResult  {risk, tier_floor, rule_hits: list[str], forced_reasons: list[str]}
```

```python
vigil_ml.features.build_features(payment, user_state, payee_state) -> dict  # the 16 features
vigil_ml.rules.apply_rules(features, payee_state, risk) -> RuleResult
vigil_ml.scorer.Scorer.load(dir).score(features) -> (risk, drivers)
```

- `usual_hour` is a circular mean in IST, 0 to 24.
- `first_seen_ts` is `None` if the payee was never seen.
- `reports_30d` counts distinct reporters in the 30 days before the payment, using only earlier reports.
- `confirmed_scam` is true at 3 or more distinct reporters in that window, or risk band 3.
- A payer with fewer than 5 payments uses the population values in `population.json` inside the artifact directory (VIGIL_MODEL_DIR, default ml/artifacts) (keys `median_amount`, `p90_amount`, `usual_hour`, computed from the training split). A missing file is a hard error. The model files live in the same directory.
- `rule_hits` holds rule ids and `forced_reasons` holds reason codes, both as defined in `contracts/tiers.json`.
- `drivers` is a list of `{feature, contribution}` (SHAP). The API maps each feature to a reason code using `contracts/reason_codes.json`, adds the `anomaly_score` contribution to R03, and fills the template in the requested language. Feature names and order are fixed by `contracts/features.json`.

## Integration notes

1. `payment`, `user_state` and `payee_state` are plain dicts. `RuleResult` is a dataclass read by attribute (`result.risk`).
2. `None` in a `user_state` value means "use population stats". `build_features` must never fail on `None`.
3. `Scorer.version` is a required string attribute.
4. `build_features` reads `population.json` lazily from the directory in the `VIGIL_MODEL_DIR` environment variable (default `ml/artifacts`), caches it, and fails loudly if it is missing. The API sets `VIGIL_MODEL_DIR` before loading.

## Deployment

The API runs as one Docker service on Render (`render.yaml`), with `ml/vigil_ml`, `ml/artifacts` and `contracts/` in the image, and the web app is a static Vite build on Vercel (`web/vercel.json`). The API creates and seeds its database on start when none exists. On the free plan that file is lost on every restart, so data is for demos only. Steps are in [DEPLOY.md](DEPLOY.md).
