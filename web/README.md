# web

Owner: Nikhil. Vigil demo payment app (React, TypeScript, Vite). It calls the API in [docs/API_CONTRACT.md](../docs/API_CONTRACT.md) before the PIN step and shows the allow, nudge, hold and block flows.

## What is simulated
- **Payments:** no bank or UPI integration. No money moves.
- **PIN step:** a confirmation screen. The app never has a PIN or password field.
- **Call state:** a switch on the form, because phones restrict apps from reading it.
- **What Vigil saw:** this panel ("Why?" on narrow screens) shows only what the app sent and what the API returned, including the scorer name from `/v1/health`.
- **Scores:** the deployed API runs the model from `ml/`, trained on synthetic data. The local commands below set `VIGIL_SCORER` to `stub`, which runs a STUB scorer (hand-picked weights, not a trained model). All data is synthetic.
- **Dashboard:** `/dashboard` shows what the API recorded for demo payments. It refreshes only when you press Refresh. The API returns reason codes there, so the page reads the sentences from `contracts/reason_codes.json`.

## Run (Windows, PowerShell)

Needs Node 22 (the tools need at least 20.19) and Python 3.11. Run every block from the repository root.

First time only:

```powershell
cd api
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
cd ..\web
npm ci
Copy-Item .env.example .env.local
```

Terminal 1, the API:

```powershell
cd api
$env:VIGIL_SCORER = "stub"
$env:VIGIL_ALLOWED_ORIGINS = "http://localhost:5173"
.venv\Scripts\python -m uvicorn app.main:create_app --factory --port 8000
```

Terminal 2, the web app:

```powershell
cd web
npm run dev
```

Open http://localhost:5173. Use that exact address: the API does not allow `127.0.0.1`.

## Deploy
See [docs/DEPLOY.md](../docs/DEPLOY.md).

## Test and build

```powershell
cd web
npm test
npm run build
```

## Demo tips
- **Demo shortcuts**, at the bottom of the payment form, fills in four scenarios. Press Pay afterwards.
- For a nudge, pay a new contact 500 with the call switch on.
- Press **Reset demo data** before each demo. Past choices change later scores, and seeded reports age out.

## Waking the API
A free server sleeps when idle. On load, and after Retry, the app waits up to 240 seconds for `GET /v1/health` and shows "Waking the Vigil service". All other calls stop after 6 seconds. While the tab is visible, the app also calls health every 10 minutes so the server does not sleep during a demo.

## Design system
- **Tokens:** all colours and type sizes are variables at the top of `src/styles.css`. Components use the names, never a hex value. The dark theme only changes the colours.
- **Orange** marks the logo dot, the active tab and at most one key box per screen. It never means a warning.
- **States** always have an icon and a word. `src/MoneyPath.tsx` draws the payment as a line from the payer to the payee.
- **Fonts** are self-hosted (`src/fonts.ts`), so the app works offline. Their licences ship in `public/font-licenses.txt`. The icon licence is in `src/Icons.tsx`.
- The Light/Dark and language choices are kept in the browser's `localStorage`.

## Languages
Strings are in `src/i18n`. English, Hindi and Telugu are complete. A fluent reader must review Hindi and Telugu before the demo. Reason sentences live in `contracts/reason_codes.json`. The API returns them in the language of the request, and the app reads the same file for the dashboard and for a language change after a payment was checked.

The hold screen at phone width: [Hindi](../docs/screenshots/hold-hi.png), [Telugu](../docs/screenshots/hold-te.png).
