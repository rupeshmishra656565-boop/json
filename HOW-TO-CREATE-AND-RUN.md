# How to create and run this project — from zero, no coding knowledge needed

You do NOT have to type all the code yourself. The full code is already
written in this zip. You only have to install 3 tools, unzip, and run 2 commands.

## Step 0 — Install these 3 things on your computer

1. **Python** — https://www.python.org/downloads/
   Tick "Add Python to PATH" during install. Check it worked:
   `python --version` or `python3 --version`
2. **Node.js (LTS)** — https://nodejs.org/
   This gives you `node` and `npm`. Check: `node --version` and `npm --version`
3. **VS Code** — https://code.visualstudio.com/
   This is only to open and see the code. You do not have to write code in it.

## Step 1 — Get the code

Download `json-extractor-web.zip` and unzip it. You will get a folder:

```
json-extractor-web/
  start.sh                     <- run this, it starts everything
  README.md                    <- full project docs
  GET-OAUTH-CREDENTIALS.md     <- 5-minute Google setup (Step 3 below)
  backend/                     <- Python code (the brain)
  frontend-next/               <- Next.js code (the website you see)
  frontend/index.html          <- old single-page website (backup)
```

## Step 2 — Open the folder in a terminal

- Windows: open the folder, right-click > "Open in Terminal", or open
  Command Prompt / PowerShell and `cd` into the folder.
- Mac: right-click the folder > "New Terminal at Folder".
- Linux: open a terminal in the folder.

Check you are in the right place:

```bash
ls
# you should see: start.sh  backend  frontend-next  README.md
```

## Step 3 — Get your Google OAuth (5 minutes, do once)

Follow `GET-OAUTH-CREDENTIALS.md` in the folder. In short:

1. In Google Cloud Console, create a project named `json-extractor-app`.
2. Enable 4 APIs in it: IAM, Service Usage, Cloud Resource Manager,
   Organization Policy.
3. OAuth consent screen > User Type External > add your own Gmail as a
   Test User. (In Testing mode only test users can log in. If you later
   Publish the app, anyone can log in and you do not need to add emails.)
4. Credentials > Create Credentials > OAuth client ID > Web application >
   Authorized redirect URI: `http://localhost:8000/auth/callback`
5. Copy the Client ID and Client Secret.

## Step 4 — Put the OAuth values in backend/.env

```bash
cp backend/.env.example backend/.env
```

Then open `backend/.env` in VS Code / Notepad and fill in only these 2 lines:

```
GOOGLE_CLIENT_ID=<paste your Client ID here>
GOOGLE_CLIENT_SECRET=<paste your Client Secret here>
```

Do NOT share this file. The secret is like a password.

## Step 5 — Run it (one command)

```bash
./start.sh
```

First time it will create `backend/.venv` and install Python packages,
then install the frontend packages. That takes 2-5 minutes. After that:

- Backend: http://localhost:8000
- Frontend: http://localhost:3000

Open http://localhost:3000, click Login with Google, pick the account
that owns your $300 trial project, pick that project, click Start extraction.

To stop everything: press Ctrl+C in the terminal.

## If ./start.sh does not work on Windows

Windows does not run `.sh` files directly. Use Git Bash, or run the
two parts by hand in two terminals:

Terminal 1 — backend:
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --port 8000
```

Terminal 2 — frontend:
```bash
cd frontend-next
npm install
npm run dev
```

## What the code does — file by file

### Backend — Python + FastAPI (`backend/`)

| File | What it does |
|---|---|
| `main.py` | The server. Routes: `/` (website), `/auth/login`, `/auth/callback`, `/api/me`, `/api/start`, `/api/jobs/{id}`, `/api/download/{id}` |
| `requirements.txt` | Python packages to install: `fastapi`, `uvicorn`, `google-api-python-client`, `google-auth`, `python-dotenv`, `itsdangerous` |
| `auth/google_oauth.py` | Builds the Google login URL and exchanges the code for a token |
| `jobs/job_runner.py` | The whole job in order: enable Gemini APIs > fix org policy > create 3 service accounts > add 3 roles each > create 3 JSON keys > zip them |
| `services/enable_api.py` | Enables `aiplatform.googleapis.com` + `generativelanguage.googleapis.com` |
| `services/org_policy.py` | Turns `DisableServiceAccountKeyCreation` Off (once only) |
| `services/service_account.py` | Creates one service account with a random name |
| `services/iam_roles.py` | Adds `roles/aiplatform.admin`, `roles/serviceusage.serviceUsageConsumer`, `roles/iam.serviceAccountUser` |
| `services/key_creator.py` | Creates a JSON key, retries up to ~15 min while the org policy propagates |
| `services/zipper.py` | Zips `sa-1.json`, `sa-2.json`, `sa-3.json` into `gemini-keys.zip` and deletes them after download |
| `services/helpers.py` | Builds an authenticated Google API client from the user's token |
| `utils/random_name.py` | Makes random names like `gemini-sa-a1b2c3` |
| `.env.example` | Template for `.env` — copy it, never commit the real `.env` |

### Frontend — Next.js 14 + TypeScript (`frontend-next/`)

| File | What it does |
|---|---|
| `package.json` | Frontend packages: `next`, `react`, `react-dom`, `typescript`. Commands: `npm run dev`, `npm run build`, `npm run start` |
| `next.config.mjs` | Proxies `/api/*` and `/auth/*` to the backend on port 8000, so the login cookie works |
| `src/app/page.tsx` | `/` login page |
| `src/app/dashboard/page.tsx` | `/dashboard` — email, project picker, Start button, live progress, download |
| `src/app/download/page.tsx` | `/download?job=...` — download page for one job |
| `src/components/ProgressTracker.tsx` | Step checklist: Enable Gemini API > Org Policy > SA-1 > SA-2 > SA-3 > Zip |
| `src/lib/api.ts` | Typed functions that call the backend (`fetchMe`, `startJob`, `fetchJob`) |
| `src/app/layout.tsx` + `globals.css` | Page layout and styling |

## The 3 most important codes (so you can see what is inside)

**1. Start the job — `backend/jobs/job_runner.py` (simplified):**
```python
enable_gemini_apis(credentials, project_id)      # enable Gemini APIs
disable_key_creation_policy(credentials, project_id)  # org policy Off, once
for i in (1, 2, 3):
    sa_email = create_service_account(credentials, project_id, random_name())
    add_roles(credentials, project_id, sa_email)  # 3 roles
    key = create_key_with_retry(credentials, sa_email)
    save_json(key, f"sa-{i}.json")
make_zip(["sa-1.json", "sa-2.json", "sa-3.json"], "gemini-keys.zip")
```

**2. Start a job from the website — `frontend-next/src/lib/api.ts`:**
```typescript
export async function startJob(projectId: string): Promise<string> {
  const res = await fetch("/api/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ project_id: projectId }),
  });
  const data = await res.json();
  return data.job_id;
}
```

**3. Run everything — `start.sh`:**
```bash
./start.sh
# backend on http://localhost:8000, frontend on http://localhost:3000
```

## Common problems

| Problem | Fix |
|---|---|
| `./start.sh: permission denied` | Run `chmod +x start.sh` then `./start.sh` again |
| `GOOGLE_CLIENT_ID is missing` | You have not filled in `backend/.env` yet — see Step 4 |
| `access_blocked` on login | Your Gmail is not in Test Users — see GET-OAUTH-CREDENTIALS.md step 3.5 |
| `redirect_uri_mismatch` | The redirect URI must be exactly `http://localhost:8000/auth/callback` |
| Port 8000 / 3000 already in use | Stop the old server (Ctrl+C), or close the other terminal |
