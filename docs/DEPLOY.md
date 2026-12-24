# Deploy guide

The API goes on Render and the web app on Vercel. Do the steps in this order: each one needs the address from the one before. Commands are for Windows PowerShell.

You need a GitHub account with access to this repository, and free accounts on [render.com](https://render.com) and [vercel.com](https://vercel.com). Dashboard button names can change slightly over time.

## Limits to know first

- **Data does not last.** The free Render plan has no permanent disk. Every restart, redeploy or sleep deletes the database, and the API creates it again with the demo data.
- **The model is trained on synthetic data.** `GET /v1/health` shows `"scorer": "ml"` and the model version. Its scores say nothing about real payments.
- **There is no login.** Anyone with the address can use the API and reset the demo data. Use synthetic data only.

## 1. API on Render

1. Sign in to Render with GitHub.
2. Choose **New**, then **Blueprint**.
3. Connect this repository. If it is not listed, give Render access to it on GitHub when asked. Render reads `render.yaml` from the `main` branch.
4. Render asks for `VIGIL_ALLOWED_ORIGINS`. The Vercel address does not exist yet, so enter `http://localhost:5173` for now. Never enter `*`.
5. Confirm, and wait until the `vigil-api` service shows **Live**. The first build takes a few minutes.
6. Open the `vigil-api` service. Its address is near the top of the page and ends in `.onrender.com`. Copy it. The rest of this guide calls it the **Render URL**.
7. Open the Render URL with `/v1/health` added at the end. You should see `"status":"ok"`.

After this, every push to `main` redeploys the API.

## 2. Web app on Vercel

1. Sign in to Vercel with GitHub.
2. Choose **Add New**, then **Project**, and import this repository.
3. Set **Root Directory** to `web`. This matters: the build fails from the repository root.
4. Leave the build settings alone. `web/vercel.json` sets Vite, `npm run build` and `dist`.
5. Under **Environment Variables**, add `VITE_API_BASE_URL` with the Render URL as its value. Start it with `https://` and do not add `/v1`.
6. Choose **Deploy**. When it finishes, copy the production address, which ends in `.vercel.app`. This is the **Vercel URL**.
7. In **Settings**, find the **Node.js Version** and choose **22.x**. `web/package.json` also asks for `22.x`, and that value wins if the two differ. The app's tools need Node 20.19 or newer.

`VITE_API_BASE_URL` is built into the site. If you change it, redeploy from the **Deployments** page.

## 3. Let the web app call the API

1. On Render, open `vigil-api`, then **Environment**.
2. Set `VIGIL_ALLOWED_ORIGINS` to the exact Vercel URL: `https://`, no path and no `/` at the end. To keep local development working too, separate addresses with a comma:

   ```text
   https://YOUR-APP.vercel.app,http://localhost:5173
   ```

3. Save and let the service redeploy.
4. Open the Vercel URL. You may see "Waking the Vigil service" for a minute or more, then "Who are you?" with six names.

Vercel also makes a separate preview address for each branch. Those are not in the list, so they show "Waking the Vigil service" for 90 seconds and then "Cannot reach the Vigil service". That is expected.

## 4. Smoke test

Replace the first two addresses, then run each block in the same PowerShell window.

```powershell
$api = "https://YOUR-API.onrender.com"
$web = "https://YOUR-APP.vercel.app"
```

**Health.** Expect `"status":"ok"` and `"scorer":"ml"`:

```powershell
curl.exe -sS --max-time 120 "$api/v1/health"
```

**Personas.** Expect six people, from Asha to Kavya:

```powershell
curl.exe -sS "$api/v1/demo/personas"
```

**Score.** Asha gets a request for 25,000 from someone new. Expect `"tier":"hold"` and `"hold_seconds":60`:

```powershell
@{
  payer_id = "payer_demo_1"; payee_id = "payee_new_1"; amount_inr = 25000
  request_type = "pull"; timestamp = (Get-Date).ToString("yyyy-MM-ddTHH:mm:sszzz")
  active_call = $false; lang = "en"
} | ConvertTo-Json | Set-Content -Encoding ascii "$env:TEMP\vigil-score.json"
curl.exe -sS -X POST "$api/v1/score" -H "Content-Type: application/json" --data-binary "@$env:TEMP\vigil-score.json"
```

**Web app access.** Expect a line `access-control-allow-origin:` followed by the Vercel URL. If it is missing, repeat step 3:

```powershell
curl.exe -sS -D - -o NUL -H "Origin: $web" "$api/v1/health"
```

Then in the browser:

- [ ] The Vercel URL shows six names.
- [ ] `/dashboard` on the Vercel URL opens the dashboard, not a 404.
- [ ] Demo shortcuts, "Request from a new payee above 10,000", Pay: shows "On hold".
- [ ] Demo shortcuts, "Reported account", Pay: shows "Blocked".
- [ ] "Reset demo data" shows "Demo data was reset."

## 5. Before every demo or recording

The free API sleeps after 15 minutes without requests. Render says waking takes about a minute. The API also loads the model on a small CPU share, so it can take longer than the app's 90-second wait. If it does, press **Retry**.

- **On load,** the app shows "Waking the Vigil service" and waits up to 90 seconds. After that it shows "Cannot reach the Vigil service", and **Retry** starts the wait again.
- **While the app is open in a visible tab,** it calls the health address every 10 minutes, so the server stays awake. This stops when the tab is hidden or closed, and does not run on `/dashboard`.

The keep-alive cannot wake a server that is already asleep, so before presenting or recording:

1. Open the Render URL with `/v1/health` once and wait for `"status":"ok"`.
2. Open the app and choose a person.
3. Open **Demo shortcuts** and press **Reset demo data**.
4. Keep the app's tab visible until you start.

## Problems

| What you see | What to check |
|--------------|---------------|
| "Cannot reach the Vigil service" | Press Retry: the app then waits up to 90 seconds for the API to wake. If the message returns, check `VITE_API_BASE_URL` and `VIGIL_ALLOWED_ORIGINS`. |
| Health works but the app does not | `VIGIL_ALLOWED_ORIGINS` must match the Vercel URL exactly, with no `/` at the end. |
| Vercel build cannot find `package.json` | Set **Root Directory** to `web`. |
| Render deploy fails at start | Read the service's **Logs**. With `VIGIL_SCORER=ml`, the API refuses to start if a model file is missing, and the log names the file. |
| A new version is broken | Render and Vercel both let you roll back to an earlier deploy from the deploy list. |

## Switching the scorer

`render.yaml` sets `VIGIL_SCORER` to `ml`. To run without the model, change it to `stub` there and push to `main`. The STUB scorer uses hand-picked weights and is not a trained model.
