"""FastAPI backend for the Google Cloud JSON extractor.

Production-ready. Dev and production are the same code; behaviour is
driven by environment variables (see backend/.env.example and the
root .env.production.example).

Endpoints:
  GET  /health                  -> {"status": "ok"} (hosting health checks)
  GET  /                        -> the frontend (frontend/index.html)
  POST /api/access/verify       -> enter a Hydra Crypto access key (5 min, single-use)
  GET  /api/access/status       -> does this browser have access?
  POST /api/admin/keys          -> admin generates a new access key
  GET  /api/admin/keys          -> admin lists active access keys
  GET  /auth/login              -> redirect to Google sign-in (needs access key first)
  GET  /auth/callback           -> Google redirects back here; creates a session
  GET  /auth/logout             -> clear session
  GET  /api/me                  -> signed-in email + list of the user's projects
  POST /api/start               -> start an extraction job {project_id}
  GET  /api/jobs/{job_id}       -> job status + live progress log
  GET  /api/download/{job_id}   -> download gemini-keys.zip (one-time, then deleted)

Run locally (dev only):
  cd backend && cp .env.example .env   # fill in GOOGLE_CLIENT_ID / SECRET
  pip install -r requirements.txt
  uvicorn main:app --reload --port 8000
  Open http://localhost:8000

Deploy (production): see DEPLOY-PRODUCTION.md at the project root.
"""
import asyncio
import os
import secrets
import string
import time
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from itsdangerous import BadSignature, URLSafeSerializer
from starlette.background import BackgroundTask

from auth.google_oauth import SESSIONS, build_auth_url, exchange_code, new_session_id
from jobs.job_runner import JobFailed, run_extraction
from services.helpers import authed_service
from services.project_creator import create_project

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
TMP_DIR = Path(os.environ.get("TMP_DIR", BASE_DIR / "tmp_keys"))
DOWNLOAD_TTL = int(os.environ.get("DOWNLOAD_TTL_SECONDS", "600"))
FRONTEND_DIR = BASE_DIR.parent / "frontend"

# ------------------------------------------------------------------ env
ENV = os.environ.get("ENV", os.environ.get("ENVIRONMENT", "development")).lower()
PRODUCTION = ENV in ("production", "prod") or os.environ.get("PRODUCTION") == "1"

_DEV_SECRETS = {"", "dev-secret-change-me", "change-me-to-a-random-string"}
_SESSION_SECRET = os.environ.get("SESSION_SECRET", "")
if PRODUCTION and _SESSION_SECRET in _DEV_SECRETS:
    # Fail fast: a production server must never sign session cookies
    # with a guessable default secret. Set a long random SESSION_SECRET
    # in the hosting dashboard (generate with:
    # python -c "import secrets; print(secrets.token_hex(32))").
    raise RuntimeError(
        "SESSION_SECRET is missing or still a dev default while "
        "ENV=production. Set a long random SESSION_SECRET."
    )
signer = URLSafeSerializer(_SESSION_SECRET or "dev-secret-change-me")


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


# Cookies.
# Primary path is the same-origin proxy: the browser only ever talks to
# the frontend origin, which rewrites /api/* and /auth/* to this backend,
# so SameSite=Lax + Secure (in production) is correct and sufficient —
# including Vercel frontend + Render backend, because the browser still
# sees only the frontend origin.
# Only set COOKIE_SAMESITE=none if you call this backend directly from
# the browser on a *different* origin. Browsers reject SameSite=None
# without Secure, so that combination is refused in production.
COOKIE_SECURE = _env_bool("COOKIE_SECURE", PRODUCTION)
COOKIE_SAMESITE = os.environ.get("COOKIE_SAMESITE", "lax").lower()
if COOKIE_SAMESITE not in ("lax", "strict", "none"):
    raise RuntimeError("COOKIE_SAMESITE must be lax, strict or none.")
if PRODUCTION and COOKIE_SAMESITE == "none" and not COOKIE_SECURE:
    raise RuntimeError("COOKIE_SAMESITE=none requires COOKIE_SECURE=1 in production.")


def _cookie_kwargs() -> dict:
    return {"httponly": True, "secure": COOKIE_SECURE,
            "samesite": COOKIE_SAMESITE, "path": "/"}


# Where the Next.js frontend lives. After Google login the user is sent
# back here (default http://localhost:3000/dashboard in dev). In
# production this is the live frontend URL, e.g.
# https://json-extractor.vercel.app — set FRONTEND_URL to it.
# Leave unset to keep the old single-page frontend at / as home.
FRONTEND_URL = os.environ.get("FRONTEND_URL", "").rstrip("/")

# CORS: only the origins you list. No wildcard, ever, in production —
# the same-origin proxy is the normal path, CORS is only a fallback for
# direct browser calls to this backend. In dev the default is localhost.
if os.environ.get("CORS_ORIGINS"):
    _cors_origins = [o.strip() for o in os.environ["CORS_ORIGINS"].split(",") if o.strip()]
elif FRONTEND_URL:
    _cors_origins = [FRONTEND_URL]
elif PRODUCTION:
    _cors_origins = []  # proxy-only; no direct cross-origin calls allowed
else:
    _cors_origins = ["http://localhost:3000", "http://127.0.0.1:3000"]
if PRODUCTION and "*" in _cors_origins:
    raise RuntimeError("CORS_ORIGINS must not contain '*' in production.")

# REDIRECT_URI must match the OAuth client exactly. In production it must
# be https://<your-frontend-domain>/auth/callback — the frontend proxies
# /auth/callback to this backend, so Google redirects to the frontend
# domain, never to the backend domain directly. See DEPLOY-PRODUCTION.md.
REDIRECT_URI = os.environ.get("REDIRECT_URI", "")

app = FastAPI(title="Google Cloud JSON Extractor")
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.middleware("http")
async def _security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if PRODUCTION:
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains")
    return response

# ------------------------------------------------------------------ state
# PRODUCTION NOTE — single-instance state.
# Sessions and jobs live in memory, in exactly two places:
#   * SESSIONS — auth/google_oauth.py (session_id -> Google credentials)
#   * JOBS     — here (job_id -> progress / zip path)
# That is fine for one server (Render free tier, one VPS, Docker Compose).
# If you ever run two or more backend instances behind a load balancer,
# move both dicts to Redis (one shared store) and move the zip/JSON files
# to a short-lived object store — the rest of the code does not need to
# change, only these two stores and TMP_DIR. No tokens or keys are ever
# logged or printed anywhere in this codebase.
JOBS: dict[str, dict] = {}
# state (OAuth CSRF) -> True, one-time use
OAUTH_STATES: set[str] = set()

# ---------------------------------------------------------------- access keys
# "Key login" gate, by Hydra Crypto.
# Admin generates a key (POST /api/admin/keys, admin secret required).
# Each key is single-use and expires 5 minutes (300 s) after generation
# if it is not used. Once a user enters a valid key, they get an
# access session (cookie, 1 hour) and can then do Google login and
# extraction — the 5-minute limit is on the KEY, not on their session,
# because an extraction takes longer than 5 minutes.
# Keys live in memory, like sessions/jobs: Render free tier sleep /
# restart wipes them, and the admin must generate new ones.
ACCESS_KEY_TTL_SECONDS = 300
ACCESS_SESSION_TTL_SECONDS = 3600
ADMIN_SECRET = os.environ.get("ADMIN_SECRET", "")
# Master admin account — easy login on /admin with a username + password,
# instead of pasting the admin secret every time. Set in Render env vars:
#   ADMIN_USERNAME=admin
#   ADMIN_PASSWORD=<choose a long password, keep it private>
# If ADMIN_PASSWORD is not set, the existing ADMIN_SECRET works as the
# master password (username "admin"). Login lasts 8 hours (cookie).
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
ADMIN_SESSION_TTL_SECONDS = 8 * 3600
# code -> {"created_at": float, "expires_at": float, "used": bool}
ACCESS_KEYS: dict[str, dict] = {}


def _new_access_key() -> str:
    alphabet = string.ascii_uppercase + string.digits
    while True:
        code = "HYDRA-" + "".join(secrets.choice(alphabet) for _ in range(4)) \
            + "-" + "".join(secrets.choice(alphabet) for _ in range(4))
        if code not in ACCESS_KEYS:
            return code


def _access_key_status(code: str) -> dict | None:
    key = ACCESS_KEYS.get(code)
    if not key:
        return None
    now = time.time()
    return {
        "code": code,
        "used": key["used"],
        "expires_in_seconds": max(0, int(key["expires_at"] - now)),
        "expired": now >= key["expires_at"],
    }


def _has_admin(request: Request) -> bool:
    # Master login cookie (set by POST /api/admin/login, 8 hours).
    cookie = request.cookies.get("admin")
    if cookie:
        try:
            if signer.loads(cookie) == "admin:master":
                return True
        except BadSignature:
            pass
    # Old way: X-Admin-Secret header, still works for API calls.
    return bool(ADMIN_SECRET) and request.headers.get("X-Admin-Secret") == ADMIN_SECRET


def _require_admin(request: Request) -> None:
    if not ADMIN_SECRET and not ADMIN_PASSWORD:
        raise HTTPException(
            status_code=503,
            detail="Admin login is not configured — set ADMIN_USERNAME and "
                   "ADMIN_PASSWORD (or ADMIN_SECRET) in the hosting dashboard "
                   "(Render env vars).",
        )
    if not _has_admin(request):
        raise HTTPException(status_code=401, detail="Not logged in as admin")


def _has_access(request: Request) -> bool:
    # Master admin is also allowed to extract — admin login unlocks
    # JSON extraction itself, it is not a separate key-only login.
    if _has_admin(request):
        return True
    cookie = request.cookies.get("access")
    if not cookie:
        return False
    try:
        payload = signer.loads(cookie)
    except BadSignature:
        return False
    return isinstance(payload, str) and payload.startswith("access:")


def _require_access(request: Request) -> None:
    if not _has_access(request):
        raise HTTPException(
            status_code=401, detail="Access key required — enter a key first")


# ---------------------------------------------------------------- helpers
def _home_url() -> str:
    """Where to send the user after login/logout: the Next.js app if
    FRONTEND_URL is set, otherwise the built-in single-page frontend."""
    return f"{FRONTEND_URL}/dashboard" if FRONTEND_URL else "/"


def _delete_job_files(job_id: str) -> None:
    job = JOBS.get(job_id)
    if not job:
        return
    for p in [job.get("zip_path"), *(job.get("json_paths") or [])]:
        if p:
            try:
                os.remove(p)
            except FileNotFoundError:
                pass
    job["status"] = "expired"
    job["zip_path"] = None


def _session(request: Request) -> dict | None:
    cookie = request.cookies.get("session")
    if not cookie:
        return None
    try:
        session_id = signer.loads(cookie)
    except BadSignature:
        return None
    return SESSIONS.get(session_id)


def _require_session(request: Request) -> tuple[str, dict]:
    session = _session(request)
    if not session:
        raise HTTPException(status_code=401, detail="Not signed in")
    return session["session_id"], session


def _schedule_cleanup(job_id: str, delay: int = DOWNLOAD_TTL):
    async def _cleanup():
        await asyncio.sleep(delay)
        _delete_job_files(job_id)

    asyncio.create_task(_cleanup())


# ---------------------------------------------------------------- health
@app.get("/health")
def health():
    return {"status": "ok"}


@app.head("/health")
def health_head():
    # UptimeRobot's HTTP(S) monitor checks with HEAD by default.
    # A GET-only route returns 405 to HEAD, which UptimeRobot
    # reports as "405 Method Not Allowed" — so allow HEAD too.
    return Response(status_code=200)


# ---------------------------------------------------------------- frontend
@app.get("/", response_class=HTMLResponse)
def index():
    return (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")


# ---------------------------------------------------------------- access keys
@app.get("/api/access/status")
def access_status(request: Request):
    return {"has_access": _has_access(request)}


@app.post("/api/access/verify")
async def access_verify(request: Request):
    body = await request.json()
    code = (body.get("key") or "").strip().upper()
    key = ACCESS_KEYS.get(code)
    if not key:
        raise HTTPException(status_code=401, detail="Wrong key — ask the admin for a new key")
    if key["used"]:
        raise HTTPException(status_code=401, detail="This key was already used — ask the admin for a new key")
    if time.time() >= key["expires_at"]:
        raise HTTPException(status_code=401, detail="This key expired after 5 minutes — ask the admin for a new key")
    key["used"] = True
    resp = {"ok": True}
    from fastapi.responses import JSONResponse
    out = JSONResponse(resp)
    out.set_cookie("access", signer.dumps(f"access:{code}"),
                   max_age=ACCESS_SESSION_TTL_SECONDS, **_cookie_kwargs())
    return out


@app.get("/api/admin/status")
def admin_status(request: Request):
    return {"logged_in": _has_admin(request)}


@app.post("/api/admin/login")
async def admin_login(request: Request):
    body = await request.json()
    username = (body.get("username") or "").strip()
    password = body.get("password") or ""
    # Master password: ADMIN_PASSWORD if set, else the existing ADMIN_SECRET.
    master_password = ADMIN_PASSWORD or ADMIN_SECRET
    if not master_password:
        raise HTTPException(
            status_code=503,
            detail="Admin login is not configured — set ADMIN_USERNAME and "
                   "ADMIN_PASSWORD in Render env vars.",
        )
    if username != ADMIN_USERNAME or not secrets.compare_digest(password, master_password):
        raise HTTPException(status_code=401, detail="Wrong username or password")
    from fastapi.responses import JSONResponse
    out = JSONResponse({"ok": True})
    out.set_cookie("admin", signer.dumps("admin:master"),
                   max_age=ADMIN_SESSION_TTL_SECONDS, **_cookie_kwargs())
    return out


@app.post("/api/admin/logout")
def admin_logout():
    from fastapi.responses import JSONResponse
    out = JSONResponse({"ok": True})
    out.delete_cookie("admin", **_cookie_kwargs())
    return out


@app.post("/api/admin-extract/grant")
def admin_extract_grant():
    # /admin-extract is direct access by design: no admin login, no
    # access key on that page. Opening the link grants 1 hour of access.
    # Anyone with the link can use it — with their OWN Google account
    # for extraction. Keep the link private; it is the only protection.
    from fastapi.responses import JSONResponse
    out = JSONResponse({"ok": True})
    out.set_cookie("access", signer.dumps("access:admin-extract"),
                   max_age=ACCESS_SESSION_TTL_SECONDS, **_cookie_kwargs())
    return out


@app.post("/api/admin/keys")
def admin_create_key(request: Request):
    _require_admin(request)
    code = _new_access_key()
    now = time.time()
    ACCESS_KEYS[code] = {"created_at": now, "expires_at": now + ACCESS_KEY_TTL_SECONDS, "used": False}
    return {"code": code, "expires_in_seconds": ACCESS_KEY_TTL_SECONDS}


@app.get("/api/admin/keys")
def admin_list_keys(request: Request):
    _require_admin(request)
    return {"keys": [s for s in (_access_key_status(c) for c in list(ACCESS_KEYS)) if s]}


@app.post("/api/admin/keys/{code}/revoke")
def admin_revoke_key(code: str, request: Request):
    _require_admin(request)
    ACCESS_KEYS.pop(code.upper(), None)
    return {"ok": True}


# ---------------------------------------------------------------- auth
@app.get("/auth/login")
def login(request: Request):
    _require_access(request)
    if not os.environ.get("GOOGLE_CLIENT_ID") or not os.environ.get("GOOGLE_CLIENT_SECRET"):
        raise HTTPException(
            status_code=503,
            detail="Google OAuth is not configured — set GOOGLE_CLIENT_ID and "
                   "GOOGLE_CLIENT_SECRET in the hosting dashboard (see "
                   "DEPLOY-PRODUCTION.md), not in a file.",
        )
    if not REDIRECT_URI:
        raise HTTPException(
            status_code=503,
            detail="REDIRECT_URI is not set. In production it must be "
                   "https://<your-frontend-domain>/auth/callback and must "
                   "match the OAuth client exactly.",
        )
    if PRODUCTION and not REDIRECT_URI.startswith("https://"):
        raise HTTPException(
            status_code=503,
            detail="REDIRECT_URI must be https:// in production "
                   "(Google does not accept plain http for a live site).",
        )
    url, state = build_auth_url()
    OAUTH_STATES.add(state)
    resp = RedirectResponse(url)
    resp.set_cookie("oauth_state", state, max_age=600, **_cookie_kwargs())
    return resp


@app.get("/auth/callback")
def callback(request: Request, code: str = "", state: str = ""):
    if state not in OAUTH_STATES or state != request.cookies.get("oauth_state"):
        raise HTTPException(status_code=400, detail="Invalid OAuth state")
    OAUTH_STATES.discard(state)
    creds = exchange_code(code, state)
    session_id = new_session_id()
    SESSIONS[session_id] = {"session_id": session_id, "credentials": creds}
    resp = RedirectResponse(_home_url())
    resp.set_cookie("session", signer.dumps(session_id),
                    max_age=3600, **_cookie_kwargs())
    resp.delete_cookie("oauth_state", **_cookie_kwargs())
    return resp


@app.get("/auth/logout")
def logout(request: Request):
    session = _session(request)
    if session:
        SESSIONS.pop(session["session_id"], None)
    resp = RedirectResponse(_home_url())
    resp.delete_cookie("session", **_cookie_kwargs())
    return resp


# ---------------------------------------------------------------- api
@app.get("/api/me")
def me(request: Request):
    _require_access(request)
    _, session = _require_session(request)
    creds = session["credentials"]
    # Email via the userinfo endpoint through the oauth2 service.
    oauth = authed_service(creds, "oauth2", "v2")
    email = oauth.userinfo().get().execute().get("email")
    # Project list via Cloud Resource Manager.
    crm = authed_service(creds, "cloudresourcemanager", "v1")
    projects = crm.projects().list(pageSize=200).execute().get("projects", [])
    return {
        "email": email,
        "projects": [
            {"projectId": p["projectId"], "name": p.get("name", p["projectId"])}
            for p in projects
        ],
    }


@app.post("/api/projects")
async def create_project_endpoint(request: Request):
    _require_access(request)
    _, session = _require_session(request)
    body = await request.json()
    name = (body.get("name") or "").strip()
    try:
        result = await asyncio.to_thread(
            create_project, dict(session["credentials"]), name)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    return result


@app.post("/api/start")
async def start(request: Request):
    _require_access(request)
    _, session = _require_session(request)
    body = await request.json()
    project_id = (body.get("project_id") or "").strip()
    if not project_id:
        raise HTTPException(status_code=400, detail="project_id is required")
    job_id = secrets.token_urlsafe(16)
    job = {"status": "running", "progress": ["Job started."],
           "zip_path": None, "json_paths": [], "error": None,
           "project_id": project_id}
    JOBS[job_id] = job

    creds = dict(session["credentials"])  # snapshot; tokens refresh inside the client

    def on_progress(msg: str):
        job["progress"].append(msg)

    async def _run():
        try:
            zip_path = await asyncio.to_thread(
                run_extraction, creds, project_id, TMP_DIR, on_progress)
            job["zip_path"] = str(zip_path)
            job["json_paths"] = [str(zip_path.parent / f"sa-{i}.json") for i in (1, 2, 3)]
            job["status"] = "done"
            _schedule_cleanup(job_id)
        except (JobFailed, Exception) as e:
            job["status"] = "failed"
            job["error"] = str(e)

    asyncio.create_task(_run())
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "status": job["status"],
        "progress": job["progress"],
        "error": job["error"],
        "download_ready": job["status"] == "done" and job["zip_path"] is not None,
    }


@app.get("/api/download/{job_id}")
def download(job_id: str):
    job = JOBS.get(job_id)
    if not job or job["status"] != "done" or not job["zip_path"]:
        raise HTTPException(status_code=404, detail="Download not available")
    path = Path(job["zip_path"])
    if not path.exists():
        raise HTTPException(status_code=410, detail="Download expired — files were deleted")
    # Mobile fix: do NOT delete the zip after the first download.
    # Android / Chrome on mobile often sends 2 requests for one download
    # (a check request, then the real download, or a resume / retry).
    # The old one-time delete deleted the zip after request 1, so
    # request 2 got "404 Not Found" and the download failed.
    # The zip is now downloadable as many times as needed for 10 minutes
    # — the cleanup scheduled when the job finished deletes it after that.
    return FileResponse(path, filename="gemini-keys.zip",
                        media_type="application/zip")
