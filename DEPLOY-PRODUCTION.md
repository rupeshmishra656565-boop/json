# Deploy to production — final, live version

This is the **live** version, not the localhost test version. `start.sh`
and `http://localhost:3000` are dev only — do not use them for the live
site. Follow this guide once, in order. No coding knowledge needed:
you will only paste values into boxes on websites and run a few commands.

What "production" means here: the website has a real public address
(`https://...`), it runs over HTTPS, login works for real users, and the
backend refuses to start if a secret is missing. Nothing in this project
is a test version any more — the same code runs in dev and in production,
and the difference is only the settings (environment variables).

---

## 0. What you need before you start

Tick these off first:

- [ ] This project on your computer (the zip, unzipped).
- [ ] A Google account that owns the $300 free-trial project.
- [ ] Your OAuth Client ID + Secret (from GET-OAUTH-CREDENTIALS.md).
      If you have not made them yet, do that guide first — it takes
      5 minutes. **You will change one thing in it for production:**
      the redirect URI (see step 1 below).
- [ ] A choice of where to host it — pick **Option A** (easiest, free)
      or **Option B** (one VPS, also fine). You do not need both.
- [ ] A long random SESSION_SECRET. Generate one now and keep it safe:
      `python -c "import secrets; print(secrets.token_hex(32))"`
      Paste the output where the guide says SESSION_SECRET. Never reuse
      the dev value and never share it.

### The redirect URI — read this, it is the step most people get wrong

Google must send the user back to **your frontend address**, not to
the backend address. The frontend then quietly passes the login on to
the backend (this is the "same-origin proxy" in `next.config.mjs`).

- Dev: `http://localhost:8000/auth/callback` (localhost only)
- Production: `https://<your-frontend-domain>/auth/callback`

Example: if your live website is `https://json-extractor.vercel.app`,
the production redirect URI is exactly
`https://json-extractor.vercel.app/auth/callback` — no trailing slash,
no `/dashboard`, and it must match character-for-character in two
places: in the Google OAuth client, and in the `REDIRECT_URI` setting
on your hosting. If they differ by even one character, Google shows
`redirect_uri_mismatch` and login fails.

### Test users vs Publish app

Your OAuth app starts in **Testing** mode. In Testing mode only the
email addresses you add as Test Users can log in (up to 100), and their
login expires after 7 days, so they have to log in again weekly.

To let anyone log in without adding their email, go to Google Cloud
Console → Google Auth Platform → Audience → **Publish app**. That
removes the need to add emails — but it does **not** remove the
"unverified app" warning, because this app asks for the
`cloud-platform` scope, which Google treats as sensitive. Until Google
verifies the app, users see an "unverified app" screen (they can still
continue by clicking Advanced → Go) and the app is capped at 100 users
in total. Full verification takes days to weeks and needs a privacy
policy page and a video demo of the app.

**Advice for your 10 users:** stay in Testing mode and add their 10
emails as Test Users. It is one job, once, and there is no verification
to wait for. Only publish if the weekly re-login becomes annoying.

---

## Option A — Vercel (frontend) + Render (backend) — easiest, free

No server to manage. Vercel hosts the website, Render hosts the backend.
Both have free tiers.

### A1. Deploy the backend on Render

1. Push this project to GitHub (create a repo, upload the folder).
   Do **not** commit any `.env` file — check `.gitignore` covers it.
2. Go to https://dashboard.render.com → **New +** → **Web Service** →
   pick your GitHub repo.
3. Settings:
   - **Name:** `json-extractor-api` (your URL will be
     `https://json-extractor-api.onrender.com` — the exact name is
     yours to choose, this is only an example pattern)
   - **Root Directory:** `backend`
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:**
     `uvicorn main:app --host 0.0.0.0 --port $PORT --proxy-headers`
   - **Instance Type:** Free
   - **Health Check Path:** `/health`
4. Go to **Environment** and add these variables (paste your real values):
   - `ENV` = `production`
   - `GOOGLE_CLIENT_ID` = your Client ID
   - `GOOGLE_CLIENT_SECRET` = your Client Secret
   - `REDIRECT_URI` = `https://<your-frontend-domain>/auth/callback`
     (you will know this after step A2 — come back and fix it then;
     Render lets you edit env vars and redeploys automatically)
   - `FRONTEND_URL` = `https://<your-frontend-domain>`
   - `CORS_ORIGINS` = `https://<your-frontend-domain>`
   - `SESSION_SECRET` = the long random secret from section 0
   - `COOKIE_SECURE` = `1`
   - `COOKIE_SAMESITE` = `lax`
   - `TMP_DIR` = `./tmp_keys`
   - `DOWNLOAD_TTL_SECONDS` = `600`
5. Click **Create Web Service**. Wait for the build. When it says Live,
   open `https://<your-backend-domain>/health` in a browser — you must
   see `{"status":"ok"}`. If you see that, the backend is up.
   (Free Render services sleep after ~15 minutes of no use, so the
   first visit can take 30–60 seconds to wake up. That is normal on
   the free tier. A sleep also clears in-memory sessions and jobs, so
   a user must log in again and restart an extraction after a wake-up.)

### A2. Deploy the frontend on Vercel

1. Go to https://vercel.com → **Add New…** → **Project** → import the
   same GitHub repo.
2. Settings:
   - **Framework Preset:** Next.js (Vercel detects it)
   - **Root Directory:** `frontend-next`
   - Leave Build / Output settings as Vercel suggests.
3. Before you click Deploy, open **Environment Variables** and add:
   - `API_BASE_URL` = `https://<your-backend-domain>`
     (the Render URL from step A1 — the frontend server proxies
     `/api/*` and `/auth/*` to it; the browser never talks to the
     backend directly)
   - Leave `NEXT_PUBLIC_API_URL` **empty** (same-origin proxy is the
     correct path — do not set it to the backend URL).
4. Click **Deploy**. Vercel gives you a URL like
   `https://json-extractor.vercel.app` — that is your
   `<your-frontend-domain>`.
5. **Now go back and fix the two redirect places:**
   - Render backend: set `REDIRECT_URI` and `FRONTEND_URL` to your
     real Vercel URL (step A1.4). Render redeploys automatically.
   - Google OAuth client: add the **production** redirect URI
     `https://<your-frontend-domain>/auth/callback` to the same OAuth
     client (Credentials → your client → Authorized redirect URIs →
     Add URI → Save). Keep the localhost one too — it does no harm and
     lets you still test locally.

### A3. Smoke test (Option A)

1. Open your Vercel URL. You must see "Get 3 Gemini JSON keys".
2. Click **Login with Google** and sign in with the account that owns
   the $300 trial project. (If you see "access blocked", that account
   is not a Test User yet — add it, or Publish the app; see section 0.)
3. Pick the $300 trial project, click **Start extraction**, and watch
   the steps: Enable Gemini API → Org Policy → SA-1 → SA-2 → SA-3 → Zip.
4. Click **Download gemini-keys.zip** and check it contains
   `sa-1.json`, `sa-2.json`, `sa-3.json`.
5. Log out and log back in — the session must survive. (On Render free,
   if the service slept in between, log in again — that is expected.)

---

## Option B — One VPS with Docker Compose

Use this if you already have a VPS (a small server from Hetzner,
DigitalOcean, Linode, or similar) and a domain pointing at it.

### B1. On the VPS

```bash
# Install Docker + Compose (once). Ubuntu/Debian example:
sudo apt update && sudo apt install -y docker.io docker-compose-plugin
sudo usermod -aG docker $USER   # log out and back in after this

# Copy the project to the VPS (from your computer, or git clone it):
scp -r json-extractor-web <user>@<your-vps-ip>:~/
ssh <user>@<your-vps-ip>
cd json-extractor-web
```

### B2. Settings

```bash
cp .env.production.example .env.production
# Open .env.production and fill in every <...> value:
#   FRONTEND_URL=https://<your-domain>
#   REDIRECT_URI=https://<your-domain>/auth/callback
#   GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET
#   SESSION_SECRET=<long random string>
nano .env.production
```

Then add the **production** redirect URI
`https://<your-domain>/auth/callback` to the same Google OAuth client
(Credentials → your client → Authorized redirect URIs → Add URI → Save).

### B3. Start it

```bash
docker compose --env-file .env.production up -d --build
docker compose ps            # both services should show "healthy"/"running"
curl http://localhost:3000/   # frontend answers (through Caddy, see B4)
```

### B4. Put HTTPS in front (Caddy — simplest)

The compose file deliberately exposes **only the frontend** (port 3000);
the backend has no public port and is reachable only through the
frontend proxy. Install Caddy and point your domain at the frontend:

```bash
sudo apt install -y caddy
```

`/etc/caddy/Caddyfile`:
```
<your-domain> {
    reverse_proxy localhost:3000
}
```

```bash
sudo systemctl reload caddy
# Open https://<your-domain> — Caddy gets the certificate automatically.
```

### B5. Smoke test (Option B)

Same checklist as A3, but at `https://<your-domain>`: login, pick the
$300 trial project, start extraction, download the zip with the 3 JSONs.

Useful commands afterwards:
```bash
docker compose logs -f backend    # watch the backend log
docker compose logs -f frontend   # watch the frontend log
docker compose down               # stop everything
docker compose --env-file .env.production up -d --build   # redeploy after a change
```

---

## Security checklist — do these before you tell anyone the URL

- [ ] HTTPS only — no `http://` production URL anywhere (the backend
      refuses `http` redirect URIs in production).
- [ ] `SESSION_SECRET` is long and random, set only in the hosting
      dashboard / `.env.production`, never in git, never shared.
- [ ] No `.env` file is committed — `.gitignore` covers `.env`,
      `backend/.env`, `.env.production`, `backend/tmp_keys/`.
- [ ] Google OAuth client has the production redirect URI and you
      removed any redirect URI you do not recognise.
- [ ] The backend is not directly public in Option B (compose exposes
      only the frontend). In Option A the backend URL is public but
      every route except `/health` and `/` needs a signed-in session.
- [ ] Keys auto-delete: the zip and the 3 JSONs are deleted from the
      server after the one-time download or after 10 minutes
      (`DOWNLOAD_TTL_SECONDS=600`). Tell users to store the zip safely
      — a JSON key can spend the project's $300 trial credit.
- [ ] Never paste a JSON key, a token, or `GOOGLE_CLIENT_SECRET` into
      chat, email, or a screenshot. If one leaks, delete that key in
      Google Cloud Console → IAM & Admin → Service Accounts → Keys.

## Known limitations (production)

- **Single instance only.** Sessions and jobs live in memory
  (see the note in `backend/main.py`). One Render service, one VPS,
  or one Docker Compose stack is fine. Do not run two backend copies
  behind a load balancer without moving SESSIONS/JOBS to Redis first.
- **Render free tier sleeps.** After ~15 minutes idle the backend
  sleeps; the first visit wakes it in 30–60 seconds and any in-flight
  session/job is lost (log in again). A paid instance, or Option B,
  removes this.
- **Google verification.** Publishing the app removes the need to add
  emails, but the "unverified app" warning and the 100-user cap stay
  until Google verifies the app (sensitive `cloud-platform` scope).
  For 10 users, stay in Testing mode and add their emails.
- **No billing/upgrade step, by design.** This app is for $300
  free-trial projects. If a trial runs out, the Google Cloud project
  itself needs attention in the console — the app does not handle that.
