"""Step F — create a JSON key for a service account.

IAM API: projects.serviceAccounts.keys.create.
The response field ``privateKeyData`` is the base64-encoded JSON credential
file. Google keeps only the public half — you get exactly one chance to
read the private half, so decode + save it immediately.

Key creation is refused while the org-policy change (Step C) is still
propagating, so create_key_with_retry retries for up to ~15 minutes
instead of failing at once.
"""
import base64
import json
import time

from googleapiclient.errors import HttpError

from .helpers import authed_service


def create_key_once(credentials, sa_email: str) -> dict:
    iam = authed_service(credentials, "iam", "v1")
    key = iam.projects().serviceAccounts().keys().create(
        name=f"projects/-/serviceAccounts/{sa_email}",
        body={"privateKeyType": "TYPE_GOOGLE_CREDENTIALS_FILE",
              "keyAlgorithm": "KEY_ALG_RSA_2048"},
    ).execute()
    return json.loads(base64.b64decode(key["privateKeyData"]).decode("utf-8"))


def create_key_with_retry(credentials, sa_email: str,
                          attempts: int = 15, wait_seconds: int = 60) -> dict:
    """Retry while the org-policy change propagates (max ~15 min).

    Only retries 403/400 errors that mention the key-creation policy;
    anything else raises immediately.
    """
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            return create_key_once(credentials, sa_email)
        except HttpError as e:
            last_error = e
            body = (e.content or b"").decode("utf-8", "ignore")
            policy_blocked = e.resp.status in (400, 403) and (
                "disableServiceAccountKeyCreation" in body
                or "SERVICE_ACCOUNT_KEY_CREATION" in body
                or "Key creation is not allowed" in body
            )
            if not policy_blocked or attempt == attempts:
                raise
            time.sleep(wait_seconds)
    raise RuntimeError(f"key creation failed for {sa_email}") from last_error
