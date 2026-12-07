# How to add this project to GitHub and Vercel — Option A

You chose Option A: Vercel (frontend) + Render (backend).
Vercel does not take a zip file. It takes the code from GitHub.
So the order is: GitHub first, then Render backend, then Vercel frontend.

## Part 1 — Add the project to GitHub (Git)

### 1. Create a GitHub account and a new repository

1. Go to https://github.com and sign in (create an account if you do not have one).
2. Top-right **+** > **New repository**.
3. Repository name: `json-extractor-web`
4. Choose **Private** (safer — only you can see it. Vercel and Render can still read it after you connect GitHub).
5. Do **not** tick "Add a README file". Leave it empty.
6. Click **Create repository**.
7. GitHub shows you a page with a URL like this — copy it, you need it below:
   `https://github.com/<your-username>/json-extractor-web.git`
   Replace `<your-username>` with your real GitHub username.

### 2. Push the code from your computer (copy-paste these commands)

Open a terminal inside the `json-extractor-web` folder (the unzipped folder),
then run these commands one by one. Replace the GitHub URL in line 5 with yours.

```bash
git init
git add .
git commit -m "Production ready JSON extractor"
git branch -M main
git remote add origin https://github.com/<your-username>/json-extractor-web.git
git push -u origin main
```

What each line does:
- `git init` — makes this folder a Git project.
- `git add .` — adds all files. `.env` files, `node_modules`, `.next` and
  `tmp_keys` are already ignored by `.gitignore`, so your secrets will NOT be uploaded.
- `git commit` — saves this version with a message.
- `git branch -M main` — names the main branch `main`.
- `git remote add origin ...` — connects your folder to the GitHub repository.
- `git push` — uploads the code to GitHub.

Before you push, check this — run `git status`. You must NOT see
`backend/.env` in the list. If you see it, stop and do not push.

GitHub will ask for a username and password. GitHub no longer accepts your
normal account password here — it wants a Personal Access Token:
GitHub > top-right photo > Settings > Developer settings >
Personal access tokens > Tokens (classic) > Generate new token >
tick `repo` > Generate. Copy that token and paste it as the password.
Or use the easier way below instead of commands.

### Easier way — no commands (VS Code or GitHub Desktop)

**VS Code way:**
1. Open the `json-extractor-web` folder in VS Code.
2. Left sidebar, click the Source Control icon (branch icon).
3. Click **Initialize Repository**, then **Publish to GitHub**,
   choose Private, and confirm. VS Code uploads it for you.

**GitHub Desktop way:**
1. Install GitHub Desktop from https://desktop.github.com, sign in with GitHub.
2. File > Add Local Repository > choose the `json-extractor-web` folder.
3. Click **Publish repository**, choose Private, click Publish.

After this, refresh https://github.com/<your-username>/json-extractor-web
in your browser — you must see your files there (backend, frontend-next, README.md, etc.).

### Later, after you change code

```bash
git add .
git commit -m "Describe what you changed"
git push
```
Vercel and Render will redeploy automatically after every push.

## Part 2 — Add the project to Vercel (frontend)

Do the Render backend first if you have not done it yet — Vercel needs the
backend URL for one setting below. See DEPLOY-PRODUCTION.md, step A1.
If you have not deployed Render yet, you can still deploy Vercel now and
add the backend URL afterwards, then click Redeploy.

### 1. Sign in to Vercel with GitHub

1. Go to https://vercel.com
2. Click **Sign Up** / **Log In** > **Continue with GitHub**.
3. Use the same GitHub account as Part 1 and click Authorize.

### 2. Import the repository

1. On the Vercel dashboard, click **Add New...** > **Project**.
2. Under "Import Git Repository", find `json-extractor-web` and click **Import**.
   If you do not see it, click "Adjust GitHub App Permissions" and give
   Vercel access to that repository, then refresh.

### 3. Settings — this is the step most people get wrong

- **Framework Preset:** Next.js — Vercel detects this automatically, leave it.
- **Root Directory:** click **Edit**, select `frontend-next`, click Save.
  Do NOT leave it as the whole project. If you leave it wrong, the build fails.
- **Build Command / Output Directory:** leave exactly as Vercel suggests.

### 4. Environment Variables — add this one before you click Deploy

Click **Environment Variables** and add:

| Name | Value |
|---|---|
| `API_BASE_URL` | `https://<your-render-backend-url>` — for example `https://json-extractor-api.onrender.com` |

Leave `NEXT_PUBLIC_API_URL` **empty**. Do not set it to the backend URL.

### 5. Deploy

1. Click **Deploy**.
2. Wait 1–2 minutes. Vercel builds the frontend.
3. When it says "Congratulations", Vercel gives you a URL like:
   `https://json-extractor.vercel.app` or `https://json-extractor-web-xyz.vercel.app`
4. Copy that URL — that is your `<your-frontend-domain>`. You need it for the next two places.

### 6. After Vercel gives you the URL — go back and fix these 2 places

1. **Render backend:** Environment > set
   `REDIRECT_URI=https://<your-vercel-url>/auth/callback`,
   `FRONTEND_URL=https://<your-vercel-url>`,
   `CORS_ORIGINS=https://<your-vercel-url>`
   Render redeploys automatically.
2. **Google OAuth client:** Credentials > click your client >
   Authorized redirect URIs > Add URI >
   `https://<your-vercel-url>/auth/callback` > Save.
   And Authorized JavaScript origins > Add URI >
   `https://<your-vercel-url>` > Save.
   Then Google Auth Platform > Audience > **Publish app** (production, no test users).

### 7. Test it

1. Open your Vercel URL. You must see "Get 3 Gemini JSON keys".
2. Click Login with Google, pick the $300 trial project, click Start extraction.
3. Download `gemini-keys.zip` and check it has `sa-1.json`, `sa-2.json`, `sa-3.json`.

## Common problems

| Problem | Fix |
|---|---|
| Vercel says "No Next.js project found" / build fails | Root Directory is wrong — it must be `frontend-next`, not the whole repo. Fix it in Project Settings > General > Root Directory, then Redeploy. |
| Vercel cannot find the repository | You picked the wrong GitHub account, or Vercel has no permission for that repo. In Vercel, Import > Adjust GitHub App Permissions. |
| `git push` asks for a password and it fails | Use a Personal Access Token as the password (see Part 1), or use VS Code / GitHub Desktop instead. |
| Login shows `redirect_uri_mismatch` | The Vercel URL in Google OAuth, in Render `REDIRECT_URI`, and the real Vercel URL are not exactly the same. Copy-paste the URL, no trailing slash, and add `/auth/callback` only in the redirect URI, not in JavaScript origins. |
| Login works but the dashboard is empty / API error | `API_BASE_URL` in Vercel is wrong or missing. It must be your Render backend URL. Fix it in Vercel > Settings > Environment Variables, then Redeploy. |
| First visit is slow (30–60 seconds) | Normal on Render free tier — the backend sleeps after ~15 minutes idle and wakes up on the first visit. |
