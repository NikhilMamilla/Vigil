# Vigil

A scam check that runs before you enter your UPI PIN.

**Live demo: https://vigil-black-tau.vercel.app**

The demo server sleeps when idle, so the first load can take a while. The page shows "Waking the Vigil service" until it is ready. All data is synthetic and no money moves.

## The problem

In many UPI scams the victim approves the payment. A caller claims to be the bank or the police, or a "refund" turns out to be a request to pay. The PIN is correct and the phone is the victim's own, so the payment looks normal. Once it is sent, a warning comes too late.

## What Vigil does

A payment app sends Vigil one request before the PIN step. Vigil compares the payment with the payer's own history and with what is known about the payee, and returns a decision with up to three plain-language reasons.

| Decision | What the user sees |
|---|---|
| Allow | Nothing extra. The payment goes to the confirm step. |
| Nudge | One reason, and a Continue button to press first. |
| Hold | Up to three reasons and a 60-second wait. The user can cancel, report the payee, or continue after the wait. |
| Block | The payment stops, with advice to call the bank. Only a payee that counts as a confirmed scam is blocked: 3 or more people reported it in 30 days, or it has the top risk band. |

Vigil is meant for UPI apps and banks to build in, to protect people who are being rushed or misled. This repository is a prototype: a demo payment app, the scoring API, the trained model and a dashboard.

## Try the four cases

1. Open the [live demo](https://vigil-black-tau.vercel.app) and choose **Asha**.
2. Open **Demo shortcuts** at the bottom of the form and press **Reset demo data**. Everyone shares the same demo data, so earlier visitors may have changed it.
3. Pick a shortcut, then press **Pay**. A shortcut only fills in the form.

| Shortcut | Payment | Result |
|---|---|---|
| Honest repeat payment | ₹700 to her usual grocer | Allow |
| Request from a new payee above 10,000 | A new contact asks for ₹25,000 | Hold |
| Impersonation: new payee, high amount, on a call | ₹49,000 to a new contact, 15 minutes into a call | Hold |
| Reported account | ₹2,000 to "Quick Refund Desk" | Block |

On a wide screen, **What Vigil saw** shows what was sent and what came back. On a phone, open **Why?** instead. The [dashboard](https://vigil-black-tau.vercel.app/dashboard) lists recent holds and blocks with their reasons.

## How it works

```mermaid
flowchart LR
    A[Demo payment app] -->|payment details, before the PIN step| B[Scoring API]
    D[(Payment history and payee reports)] --> B
    B --> C[16 features]
    C --> M[XGBoost model]
    M --> R[Safety rules]
    R --> E[Decision and reasons]
    E --> A
    A -->|cancel, continue or report| D
```

- **Model.** XGBoost reads 16 features, such as how the amount compares with the payer's usual one, whether the payee is new, the request type and the call state. It is constrained so that a larger amount never lowers the risk.
- **Rules.** Three rules sit on top and can only raise the decision. They cover confirmed scam payees, and first payments of ₹10,000 or more that come from a request or link, or are made during a call. The model alone can hold a payment but never block it.
- **Reasons.** Each reason is tied to a condition on the payment, and is shown only when that condition is true.
- **Feedback.** Cancelling, continuing and reporting update the stored history, so they affect later checks.

More detail: [architecture](docs/ARCHITECTURE.md) and [API contract](docs/API_CONTRACT.md).

## Tech stack

| Part | Built with |
|---|---|
| [web/](web/README.md) | React, TypeScript, Vite; hosted on Vercel |
| [api/](api/README.md) | Python 3.11, FastAPI, SQLAlchemy, SQLite; Docker on Render |
| [ml/](ml/README.md) | XGBoost, NumPy, pandas, scikit-learn (training only) |
| [contracts/](contracts/) | Features, reason sentences and decision thresholds, shared by all parts |

## Results (synthetic data)

Every model figure below was measured on **synthetic data**: a test period of 179,802 generated payments, 1,278 of them scams. They say nothing about real payments.

| Measure, on synthetic data | Result |
|---|---|
| Scams held or blocked | 66.98% |
| Honest payments held or blocked | 0.076% |
| Scams caught when the riskiest 1% of payments are flagged (model and rules) | 86.38% |
| PR-AUC (model and rules; 1.0 is perfect, the scam share of 0.711% is chance) | 0.861 |

The test period had been viewed once, for an earlier model version, before this version was scored on it. The [model report](ml/reports/model.md) has confidence intervals, baselines and results by scam type.

Live timing, measured on the deployed service from one laptop:

- Score round trip: p50 74 ms, p95 91 ms, over 20 calls.
- Cold start after the server had slept: 17.5 s, a single reading.

## Limitations

- **Synthetic data only.** The model has never seen a real payment, and there is no bank or UPI integration.
- **Weak on compromised contacts.** When the scammer uses an account the victim has already paid, Vigil holds or blocks only 22.25% of scams (synthetic data), against 85.41% when the payee is new.
- **Some small honest payments are held.** For some demo users, ₹300 to a new contact is enough.
- **Call state is simulated.** It is a switch on the form, because phones restrict apps from reading it.
- **Free hosting.** The server sleeps when idle and loses its data on every restart. There is no login, so never send it real data.
- **Languages.** The app and its reasons are in English, Hindi and Telugu. A fluent reader has not yet reviewed the Hindi and Telugu text.

## Run it locally

You need Python 3.11 and Node 22. The commands are for Windows PowerShell, and each block starts in the repository root.

API, in one terminal:

```powershell
cd api
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
$env:PYTHONPATH = "..\ml"
$env:VIGIL_ALLOWED_ORIGINS = "http://localhost:5173"
.venv\Scripts\python -m uvicorn app.main:create_app --factory --port 8000
```

Web app, in a second terminal:

```powershell
cd web
npm ci
Copy-Item .env.example .env.local
npm run dev
```

Open http://localhost:5173. Use that exact address, because the API allows no other. To deploy your own copy, follow the [deploy guide](docs/DEPLOY.md).

## Run the tests

API, after the setup above:

```powershell
cd api
.venv\Scripts\python -m pytest
```

Web:

```powershell
cd web
npm test
npm run build
```

Model code (this also trains small throwaway models on generated data):

```powershell
py -3.11 -m venv ml\.venv
ml\.venv\Scripts\python -m pip install -r ml\requirements.txt
cd ml
.venv\Scripts\python -m pytest
```

## Team

**Team_Abhyudaya:** Nikhil, Mukundh Dubasi, Yagna Sri Hasa Telu.
