# API contract v1.3

JSON over HTTP. The endpoints are implemented in `api/`, currently with a STUB scorer (hand-picked weights, not a trained model).

## Conventions
- **Sensitive data:** the API never accepts PIN, OTP, card or account numbers. Request bodies with unknown fields are rejected.
- **Errors:** validation failures return `422` with `{"detail": ...}`.
- **CORS:** allowed origins come from `VIGIL_ALLOWED_ORIGINS`.
- **Authentication:** none in v1. This is a demo contract and must not be exposed with real data.
- **Env vars:** `VIGIL_DB_URL` (default `sqlite:///./vigil.db`), `VIGIL_MODEL_DIR` (model artifact bundle, default `ml/artifacts`), `VIGIL_ALLOWED_ORIGINS`, `VIGIL_SCORER` (`ml` or `stub`, default `ml`).
- **Model artifacts:** the model files and `population.json` live together inside the artifact directory (`VIGIL_MODEL_DIR`, default ml/artifacts); `population.json` is read from there.
- **Versioning:** this is contract v1.3; paths stay under `/v1`. Breaking changes need a version bump and must be announced to both developers.

## GET /v1/health

```json
{"status": "ok", "model_version": "2026.01.0", "scorer": "stub"}
```

`scorer` is an additive field: `ml` or `stub` (STUB: a placeholder scorer, not a trained model).

## POST /v1/score

Request schema:

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["payer_id", "payee_id", "amount_inr", "request_type", "timestamp", "active_call"],
  "properties": {
    "payer_id": {"type": "string", "description": "Pseudonymous"},
    "payee_id": {"type": "string", "description": "Pseudonymous"},
    "amount_inr": {"type": "number", "exclusiveMinimum": 0},
    "request_type": {"enum": ["pay", "pull", "link", "qr"]},
    "timestamp": {"type": "string", "format": "date-time", "description": "ISO-8601 with offset"},
    "active_call": {"type": "boolean"},
    "call_minutes": {"type": "number", "minimum": 0, "default": 0},
    "lang": {"enum": ["en", "hi", "te"], "default": "en"}
  }
}
```

payer_id and payee_id are at most 64 characters. A payer_id must not start with cand_, because that prefix is reserved for reporter ids created by candidate-report conversion.

Response schema:

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["request_id", "risk", "tier", "hold_seconds", "reasons", "safe_action", "latency_ms"],
  "properties": {
    "request_id": {"type": "string", "format": "uuid"},
    "risk": {"type": "number", "minimum": 0, "maximum": 1},
    "tier": {"enum": ["allow", "nudge", "hold", "block"]},
    "hold_seconds": {"type": "integer", "minimum": 0, "description": "0 unless tier is hold"},
    "reasons": {
      "type": "array",
      "maxItems": 3,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["code", "text"],
        "properties": {"code": {"type": "string"}, "text": {"type": "string"}}
      }
    },
    "safe_action": {"enum": ["proceed", "cancel", "call_bank"]},
    "latency_ms": {"type": "integer", "minimum": 0}
  }
}
```

`text` is in the requested language, falling back to English when a translation is missing or empty. Tier thresholds, rules and reason limits are in `contracts/tiers.json`.

Rules, in order. Each can only raise the risk and the tier:

| Rule | When | Tier floor | Risk floor | Forced reasons |
|------|------|------------|------------|----------------|
| `R_BLOCK_CONFIRMED_SCAM` | the payee is a confirmed scam | block | 0.90 | R04, R08 |
| `R_FLOOR_PULL_NEW_HIGH` | pull or link request, first payment to the payee, INR 10,000 or more | hold | 0.60 | R02, R09, R01, R10 |
| `R_FLOOR_CALL_NEW_HIGH` (new in v1.3) | active call, first payment to the payee, INR 10,000 or more | hold | 0.60 | R05, R01, R10 |

Example request:

```json
{
  "payer_id": "payer_demo_1",
  "payee_id": "payee_new_1",
  "amount_inr": 25000,
  "request_type": "pull",
  "timestamp": "2026-12-22T21:15:00+05:30",
  "active_call": true,
  "call_minutes": 12,
  "lang": "en"
}
```

Example response:

```json
{
  "request_id": "3f2b9c1e-7a4d-4c0b-9d55-1f6a2e8b4c10",
  "risk": 0.82,
  "tier": "hold",
  "hold_seconds": 60,
  "reasons": [
    {"code": "R02", "text": "This asks you to pay money, not receive it."},
    {"code": "R01", "text": "You are paying this payee for the first time."},
    {"code": "R10", "text": "A large payment to someone new is a common scam pattern."}
  ],
  "safe_action": "cancel",
  "latency_ms": 42
}
```

## POST /v1/feedback

Request schema:

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["request_id", "outcome"],
  "properties": {
    "request_id": {"type": "string", "format": "uuid"},
    "outcome": {"enum": ["cancelled", "continued", "reported"]}
  }
}
```

| Outcome | Effect |
|---------|--------|
| `continued` | Stored as a completed payment; updates the payer baseline and payee age. |
| `reported` | Creates a report with the paying user's `payer_id` as `reporter_id`. |
| `cancelled` | On a `hold` or `block`, adds a candidate report (see below). |

```json
{"request_id": "3f2b9c1e-7a4d-4c0b-9d55-1f6a2e8b4c10", "outcome": "cancelled"}
```

Each `request_id` has one decision, `cancelled` or `continued`. `reported` is independent of the decision: it may arrive before or after it, but only once per `request_id` (a repeat returns `already_recorded`). The app sends `reported` together with `cancelled` when the user reports from a hold or block screen.

**Candidate reports.** There is at most one unconsumed candidate per payer per payee. When 3 distinct payers have each cancelled a `hold` or `block` against the same payee, those 3 candidates are consumed and 1 report is created. Its `reporter_id` is `cand_<payee_id>_<n>`, where `n` counts conversions for that payee starting at 1, and its timestamp is the time of the third cancellation. Consumed candidates are never reused.

A cancelled decision creates a candidate report only if the request has not been reported. If reported arrives after the cancel, the unused candidate for that request is removed. Unused candidates count toward conversion only when all three fall within 30 days of the third cancellation; older candidates are ignored.

| Case | Response |
|------|----------|
| Recorded | `200` `{"status": "ok"}` |
| Identical repeat | `200` `{"status": "already_recorded"}` |
| Conflicting second decision | `409` `{"detail": ...}` |
| Unknown `request_id` | `404` `{"detail": ...}` |

## Demo

### GET /v1/demo/personas
Seeded demo users with sample payees, including one known honest payee, one new payee and one reported mule payee. `kind` is `honest`, `new` or `mule`.

```json
{
  "personas": [
    {
      "payer_id": "payer_demo_1",
      "name": "Demo user 1",
      "payees": [
        {"payee_id": "payee_honest_1", "label": "Known shop", "kind": "honest"},
        {"payee_id": "payee_new_1", "label": "New contact", "kind": "new"},
        {"payee_id": "payee_mule_1", "label": "Quick Refund Desk", "kind": "mule"}
      ]
    }
  ]
}
```

### POST /v1/demo/reset
Restores seed data. No request body. Response `200`: `{"status": "ok"}`.

## Dashboard

### GET /v1/dashboard/summary?window_hours=24
`window_hours` is a positive integer, default 24.

```json
{
  "payments_scored": 120,
  "tiers": {"allow": 90, "nudge": 15, "hold": 12, "block": 3},
  "cancelled": 9,
  "continued": 80,
  "reported": 2,
  "avg_latency_ms": 38.5,
  "p95_latency_ms": 71
}
```

### GET /v1/dashboard/holds?limit=50
Most recent payments with tier `hold` or `block`, newest first. `outcome` is `null` until a decision arrives, then `cancelled` or `continued`. `reported` is tracked separately.

```json
{
  "type": "object",
  "required": ["holds"],
  "properties": {
    "holds": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["request_id", "timestamp", "payer_id", "payee_id", "amount_inr", "risk", "tier", "reason_codes", "outcome", "reported"],
        "properties": {
          "request_id": {"type": "string", "format": "uuid"},
          "timestamp": {"type": "string", "format": "date-time"},
          "payer_id": {"type": "string"},
          "payee_id": {"type": "string"},
          "amount_inr": {"type": "number", "exclusiveMinimum": 0},
          "risk": {"type": "number", "minimum": 0, "maximum": 1},
          "tier": {"enum": ["hold", "block"]},
          "reason_codes": {"type": "array", "maxItems": 3, "items": {"type": "string"}},
          "outcome": {"enum": [null, "cancelled", "continued"]},
          "reported": {"type": "boolean"}
        }
      }
    }
  }
}
```

```json
{
  "holds": [
    {
      "request_id": "3f2b9c1e-7a4d-4c0b-9d55-1f6a2e8b4c10",
      "timestamp": "2026-12-22T21:15:00+05:30",
      "payer_id": "payer_demo_1",
      "payee_id": "payee_new_1",
      "amount_inr": 25000,
      "risk": 0.82,
      "tier": "hold",
      "reason_codes": ["R02", "R01", "R10"],
      "outcome": null,
      "reported": false
    }
  ]
}
```

### GET /v1/dashboard/payees/flagged
Payees with at least one report in the last 30 days or a risk band above 0.

```json
{
  "payees": [
    {"payee_id": "payee_mule_1", "reports_30d": 4, "risk_band": 2, "confirmed_scam": true}
  ]
}
```
