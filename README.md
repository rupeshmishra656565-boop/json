# Google Cloud JSON Extractor — full-stack web app

Sign in with Google, pick your $300 free-trial project, and download a
zip with **3 Gemini service-account JSON keys**. No billing check, no
paid upgrade. No browser clicking, no Playwright/Selenium:
the backend calls the official Google Cloud APIs.

> **Going live? Read [DEPLOY-PRODUCTION.md](DEPLOY-PRODUCTION.md) first.**
> That is the production path (Vercel + Render, or one VPS with Docker
> Compose). Everything below under "Run locally" and `./start.sh` is
> **dev only** — localhost, not the live site.

## Stack

- **Backend:** Python FastAPI (`backend/`) — Google OAuth, Cloud API calls,
  job runner, zip + auto-delete.
- **Frontend:** Next.js 14, App Router, TypeScript (`frontend-next/`) —
  login, dashboard, live progress tracker, download page.
- **Fallback frontend:** the original single-page `frontend/index.html`,
  still served by the backend at `http://localhost:8000/`. It is kept
  working and is what you get if you run only the backend.

## What it does (the flow you described, mapped to APIs)

| Your manual step | What the app does |
|---|---|
| Google login | OAuth 2.0, `cloud-platform` scope |
| Enable Gemini API | Service Usage API enables `aiplatform.googleapis.com` + `generativelanguage.googleapis.com`, polls until ENABLED |
| Org policy `DisableServiceAccountKeyCreation` | Organization Policy API: override parent policy, rule Enforcement **Off**, set policy — once only; skipped if the project has no org |
| Create service account (random name) | IAM API, name like `gemini-sa-a1b2c3` |
| Add 3 roles | `roles/aiplatform.admin` (Agent Platform Administrator), `roles/serviceusage.serviceUsageConsumer`, `roles/iam.serviceAccountUser` |
| Add key → JSON | IAM API, `privateKeyData` decoded and saved immediately |
| Repeat for SA-2, SA-3 | Only create + roles + key (no API enable / org-policy repeat) |
| Zip | `sa-1.json`, `sa-2.json`, `sa-3.json` → `gemini-keys.zip`, auto-deleted after download or 10 min |

## Project structure

```
json-extractor-web/
  DEPLOY-PRODUCTION.md       # live deploy guide (Vercel+Render / Docker Compose)
  .env.production.example    # production env template (never commit the real file)
  docker-compose.yml         # one-VPS path: backend + frontend, backend not public
  backend/
    main.py                  # FastAPI: /health, /, /auth/*, /api/me, /api/start, /api/jobs, /api/download
                             # + production hardening: SESSION_SECRET fail-fast,
                             #   Secure cookies, no-wildcard CORS, security headers
    Dockerfile               # python:3.12-slim, uvicorn on $PORT, /health healthcheck
    auth/google_oauth.py     # Google OAuth login, server-side token store
                             # (SESSIONS live here — single place, see main.py)
    services/
      enable_api.py          # Step B: enable Gemini APIs + poll
      org_policy.py          # Step C: DisableServiceAccountKeyCreation -> Off (boolean enforce=False)
      service_account.py     # Step D: create service account
      iam_roles.py           # Step E: add the 3 roles
      key_creator.py         # Step F: create JSON key, retries ~15 min while org policy propagates
      zipper.py              # Step H: zip + delete
      helpers.py             # authed Google API client builder
    jobs/job_runner.py       # the whole run, in order, with live progress
    utils/random_name.py     # gemini-sa-xxxxxx names
    requirements.txt
    .env.example             # includes FRONTEND_URL + CORS_ORIGINS
  frontend-next/             # Next.js 14 App Router + TypeScript
    Dockerfile               # multi-stage standalone build (node:20-alpine)
    next.config.mjs          # rewrites /api/* and /auth/* to the backend
                             # (API_BASE_URL env — localhost dev default only)
    src/app/page.tsx         # / login page (redirects to /dashboard if signed in)
    src/app/dashboard/page.tsx  # /dashboard: email, project picker, start, progress, download
    src/app/download/page.tsx   # /download?job=…: job status + one-time download
    src/components/ProgressTracker.tsx  # step checklist + live log + failed/expired states
    src/lib/api.ts           # typed API client (credentials: include)
    README.md
  frontend/
    index.html               # original single-page UI (fallback, served by the backend)
```

## Setup (do this once, manually)

1. In Google Cloud Console, create a project for **this app itself**,
   e.g. `json-extractor-app` (separate from the user's project).
2. In that project enable: IAM API, Service Usage API, Cloud Resource
   Manager API, Organization Policy API.
3. APIs & Services → Credentials → Create Credentials → OAuth client ID
   → Web application. Add Authorized redirect URI
   `http://localhost:8000/auth/callback` (change it for production).
4. Copy the Client ID + Client Secret into `backend/.env` (see
   `backend/.env.example`). Never commit `.env`.

## Run locally (dev only)

`./start.sh` and `http://localhost:3000` are for testing on your own
computer only. For the live site, follow
[DEPLOY-PRODUCTION.md](DEPLOY-PRODUCTION.md) instead.

```bash
# Easiest: one command starts both (creates backend/.venv on first run)
./start.sh

# Or by hand:
# Terminal 1 — backend (from the project root)
cd backend
cp .env.example .env        # fill in GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET
# FRONTEND_URL=http://localhost:3000 is already in .env.example, so
# Google login returns to the Next.js dashboard.
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn main:app --reload --port 8000

# Terminal 2 — frontend (from the project root)
cd frontend-next
npm install
npm run dev                 # http://localhost:3000
```

Production build of the frontend:

```bash
cd frontend-next
npm run build
npm run start               # serves the built app on port 3000
```

Running only the backend also works — open `http://localhost:8000`
for the original single-page UI.

## How the frontend reaches the backend

By default the frontend uses same-origin rewrites: the browser calls
`/api/...` on the frontend origin and Next.js proxies it to the backend
(`API_BASE_URL` in `frontend-next/.env` / the hosting dashboard — dev
default `http://localhost:8000`, production
`https://<your-backend-domain>`). The session cookie is therefore
first-party and just works. CORS for the frontend origin is also
enabled in the backend as a fallback for direct calls, and the frontend
sends `credentials: "include"`.

## Use it

1. Open `http://localhost:3000`, click **Login with Google**, pick the
   account that **owns** the target project.
2. On the dashboard, pick the project and click **Start extraction**.
   Watch the step checklist (Enable Gemini API → Org Policy →
   SA-1 → SA-2 → SA-3 → Zip) and the live log.
3. Click **Download gemini-keys.zip**. Store it safely; the server copy
   is deleted after the one-time download or after 10 minutes.

## Verified (2026-12-07, updated 2026-12-08 for production)

- Backend: `pip install -r requirements.txt` OK; `uvicorn` starts;
  `GET /` → 200 (old UI), `GET /api/me` unauthenticated → 401,
  `GET /auth/login` without OAuth configured → 503 with a clear
  “set GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET in backend/.env” message,
  `GET /api/jobs/nope` → 404.
- Frontend: `npm install` OK; `npm run build` passes (Next.js 14.2.18;
  routes `/`, `/dashboard`, `/download`). One fix needed on the way:
  Next 14 does not support `next.config.ts`, so the config is
  `next.config.mjs`.
- Full stack live: `npm run start` on port 3000 served the login page
  (200, “Get 3 Gemini JSON keys”); `GET /api/me` and `/auth/login`
  through the Next.js proxy returned the backend’s 401 / 503, proving
  the rewrite works.
- Mocked end-to-end (no real Google credentials, Google API calls
  stubbed, real job runner + zipper): zip produced with exactly
  `sa-1.json`, `sa-2.json`, `sa-3.json`, all valid JSON.
- No secrets: `backend/.env` does not exist; `.gitignore` covers
  `backend/.env`, `.env.production`, `backend/tmp_keys/`, `frontend-next/node_modules/`
  and `frontend-next/.next/`.
- Production (2026-12-08): backend with `ENV=production` + dummy secret
  starts; `GET /health` → 200, `GET /` → 200, `/api/me` → 401,
  `/auth/login` without OAuth → 503; `npm run build` passes with
  `output: "standalone"`; `docker compose config` validated (see below —
  Docker itself is not installed in this VM, so the YAML was validated
  by parsing, not by running Docker); mocked end-to-end still produces
  `sa-1.json`, `sa-2.json`, `sa-3.json` with no billing step.

## What will fail, and what happens

- **Not Owner / not Org Policy Admin** — clear error, job stops.
- **Org policy still propagating** — key creation retries every 60s for
  up to 15 minutes before failing.
- **Random name already exists** — a new random name is generated, retried.
- **API not enabled** — enabled first, then the job continues.

## Security

- JSON keys are like passwords: they can use the project's $300 trial credit.
- Keys are never shown on screen, never logged, never committed to git.
- Everything is HTTPS-only in production; use a real `SESSION_SECRET`.
  In production the backend refuses to start if `SESSION_SECRET` is
  missing or still a dev default, and it refuses `http` redirect URIs
  and wildcard CORS. See [DEPLOY-PRODUCTION.md](DEPLOY-PRODUCTION.md).
- Sessions and jobs live in memory (single instance only). For
  multi-instance production, move them to Redis — see the note in
  `backend/main.py`. The temp files would move to a short-lived object
  store at the same time.

## Still needed from you

Your OAuth Client ID + Client Secret in `backend/.env` — without them
the app starts fine but login returns the 503 above. Follow the
step-by-step guide in [GET-OAUTH-CREDENTIALS.md](GET-OAUTH-CREDENTIALS.md)
(about 5 minutes, including the test-user step people usually miss),
then just run `./start.sh` — it starts the backend and frontend
together. No real Google Cloud run has been attempted; that needs your
credentials and your project choice.

For the live site, the same Client ID/Secret are used, but with the
production redirect URI `https://<your-frontend-domain>/auth/callback`
added to the OAuth client — see
[DEPLOY-PRODUCTION.md](DEPLOY-PRODUCTION.md). You will also need to
choose where to host it (Vercel + Render, or one VPS) — the guide
covers both.
