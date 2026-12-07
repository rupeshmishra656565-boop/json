# Get your OAuth Client ID and Secret — 5 minutes

This is the **only manual setup** the JSON extractor needs. Everything
after this is automatic. You do it once, in your Google account.

## What you are creating

A login for **the app itself** — so the app can ask Google "let this
user in". This is separate from your $300 trial project where the 3
service accounts will be created.

## Steps

### 1. Create a project for the app

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Top-left project dropdown → **New Project**
3. Name it `json-extractor-app` → **Create**
4. Make sure this new project is the one selected at the top.

### 2. Enable 4 APIs in that project

APIs & Services → Library, then enable each of these:

- IAM API (`iam.googleapis.com`)
- Service Usage API (`serviceusage.googleapis.com`)
- Cloud Resource Manager API (`cloudresourcemanager.googleapis.com`)
- Organization Policy API (`orgpolicy.googleapis.com`)

### 3. Set up the consent screen (don't skip this)

1. APIs & Services → **OAuth consent screen**
2. User Type: **External** → Create
3. Fill in only the required bits: App name `JSON Extractor`,
   your email as User support email and Developer contact email → Save
4. **Scopes:** skip / leave empty → Save
5. **Test users:** click **Add Users** and add **your own Gmail address**
   (the one that owns the $300 trial project) → Save

Why this matters: while the app is in Testing mode, Google only lets
test users sign in. If you skip this step, login will fail with
"access blocked". You do **not** need Google verification — this app
is only for you.

### 4. Create the OAuth client

1. APIs & Services → **Credentials** → **Create Credentials** →
   **OAuth client ID**
2. Application type: **Web application**
3. Name: `json-extractor-web`
4. Under **Authorized redirect URIs**, click Add URI and enter exactly:

   `http://localhost:8000/auth/callback`

   (No trailing slash. It must match `REDIRECT_URI` in `backend/.env`
   character for character.)
5. Click **Create**. A box shows your **Client ID** and **Client secret**.

### 5. Put them in `backend/.env`

```bash
cd backend
cp .env.example .env   # if you haven't already
```

Then open `.env` and fill in:

```
GOOGLE_CLIENT_ID=<paste the Client ID here>
GOOGLE_CLIENT_SECRET=<paste the Client Secret here>
```

Never share this file or commit it — the secret is like a password.

## Then run it

```bash
./start.sh        # starts backend + frontend together
```

Open `http://localhost:3000`, click **Login with Google**, sign in with
the account that **owns your $300 trial project**, pick that project,
and click **Start extraction**.

## If login fails

| What you see | Fix |
|---|---|
| `access_blocked` / "This app isn't verified" | Your email is not in Test users — go back to step 3.5 |
| `redirect_uri_mismatch` | The URI in step 4 doesn't match `REDIRECT_URI` in `.env` exactly |
| "Google OAuth is not configured" (503) | `backend/.env` is missing or the two values are empty |
| "You need Owner" during a run | You signed in with the wrong Google account — use the trial project's owner account |
