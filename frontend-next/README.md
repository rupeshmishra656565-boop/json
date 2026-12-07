# Frontend — Next.js (App Router, TypeScript)

The proper multi-page frontend for the JSON Extractor. It talks to the
FastAPI backend in `../backend/` (same API the old single-page
`../frontend/index.html` uses).

## Pages

| Page | What it does |
|---|---|
| `/` | Login page. Redirects to `/dashboard` if already signed in, otherwise shows “Login with Google” (goes to the backend `/auth/login`). |
| `/dashboard` | Signed-in email, project picker from `GET /api/me`, Start extraction button, live progress, download state. Made for a $300 free-trial project — no billing check, no paid upgrade. |
| `/download?job=<job_id>` | Download page for one job: job status + “Download gemini-keys.zip”. |

## Components

- `src/components/ProgressTracker.tsx` — step checklist (Enable Gemini
  API → Org Policy → SA-1 → SA-2 → SA-3 → Zip) derived
  from the job progress log, plus the live log and error states for
  `failed` / `expired`. Polls `GET /api/jobs/{job_id}` every 2 seconds
  from the dashboard.
- `src/lib/api.ts` — typed API client. All fetches use
  `credentials: "include"` so the session cookie is sent.

## How the frontend reaches the backend

By default `NEXT_PUBLIC_API_URL` is empty, so the browser calls the
same origin and Next.js rewrites `/api/*` and `/auth/*` to the backend
(`next.config.ts`, `API_BASE_URL`, default `http://localhost:8000`).
That makes the session cookie first-party (SameSite=Lax works) and no
CORS setup is needed for the normal flow.

If you set `NEXT_PUBLIC_API_URL` to call the backend directly, the
backend must list this origin in `CORS_ORIGINS` (see
`../backend/.env.example`).

## Run

```bash
# Terminal 1 — backend (from the project root)
cd ../backend
cp .env.example .env        # fill in GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET
uvicorn main:app --reload --port 8000

# Terminal 2 — frontend (from this folder)
npm install
npm run dev                 # http://localhost:3000
```

Production build:

```bash
npm run build
npm run start               # serves the built app on port 3000
```

The backend must be started with `FRONTEND_URL=http://localhost:3000`
in `backend/.env` so Google login redirects back to this frontend
(`/dashboard`) instead of the old single-page UI. That value is already
in `backend/.env.example`.
