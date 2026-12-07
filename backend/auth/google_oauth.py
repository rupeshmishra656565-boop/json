"""Google OAuth login (Authorization Code flow).

Scopes: cloud-platform (so the backend can call the Cloud APIs on the
user's behalf) + userinfo.email (to show who is signed in).

The access token is kept server-side only, in an in-memory session store
keyed by a signed session cookie. It is never sent to the browser.
The user must be Owner of the project they pick, or the later API calls
fail with PERMISSION_DENIED.
"""
import os
import secrets
from urllib.parse import urlencode

from dotenv import load_dotenv
from google_auth_oauthlib.flow import Flow

load_dotenv()

SCOPES = [
    "https://www.googleapis.com/auth/cloud-platform",
    "https://www.googleapis.com/auth/userinfo.email",
    "openid",
]

# session_id -> {"credentials": {...}, "email": str}
# PRODUCTION NOTE: in-memory, single-instance only. This dict and JOBS
# in main.py are the only two stores — move both to Redis if you ever
# run more than one backend instance (see main.py). Tokens are never
# logged or printed.
SESSIONS: dict[str, dict] = {}


def _redirect_uri() -> str:
    """REDIRECT_URI comes from the environment and must match the OAuth
    client exactly. Dev: http://localhost:8000/auth/callback.
    Production: https://<your-frontend-domain>/auth/callback — the
    frontend proxies /auth/callback to this backend, so Google redirects
    to the frontend domain, never to the backend domain directly.
    See DEPLOY-PRODUCTION.md."""
    uri = os.environ.get("REDIRECT_URI", "")
    if not uri:
        raise RuntimeError(
            "REDIRECT_URI is not set. Dev: "
            "http://localhost:8000/auth/callback. Production: "
            "https://<your-frontend-domain>/auth/callback")
    return uri


def _client_config() -> dict:
    return {
        "web": {
            "client_id": os.environ["GOOGLE_CLIENT_ID"],
            "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [_redirect_uri()],
        }
    }


def build_auth_url() -> tuple[str, str]:
    """Return (authorization_url, state). State is stored in the session."""
    flow = Flow.from_client_config(_client_config(), scopes=SCOPES)
    flow.redirect_uri = _redirect_uri()
    url, state = flow.authorization_url(
        access_type="offline", include_granted_scopes="true", prompt="consent"
    )
    return url, state


def exchange_code(code: str, state: str) -> dict:
    """Exchange the callback code for tokens. Returns the credentials dict."""
    flow = Flow.from_client_config(_client_config(), scopes=SCOPES, state=state)
    flow.redirect_uri = _redirect_uri()
    flow.fetch_token(code=code)
    creds = flow.credentials
    return {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
        "scopes": list(creds.scopes or SCOPES),
        "expiry": creds.expiry.isoformat() if creds.expiry else None,
    }


def new_session_id() -> str:
    return secrets.token_urlsafe(32)


def google_login_url() -> str:
    params = {
        "client_id": os.environ["GOOGLE_CLIENT_ID"],
        "redirect_uri": _redirect_uri(),
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "prompt": "consent",
    }
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)
