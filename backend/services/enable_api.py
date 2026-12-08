"""Step B — enable the Gemini APIs.

Service Usage API: services.enable, then poll services.get until the
state is ENABLED. This is the "Create Gemini API -> Enable API" step.
"""
import time
from concurrent.futures import ThreadPoolExecutor

from .helpers import authed_service

# The two APIs the Gemini keys are used with, plus the APIs the
# extraction itself needs: Cloud Resource Manager (for get/setIamPolicy
# when adding roles) and IAM (for creating service accounts / keys).
APIS = [
    "aiplatform.googleapis.com",          # Vertex AI / Agent Platform
    "generativelanguage.googleapis.com",  # Gemini API
    "cloudresourcemanager.googleapis.com",  # project IAM policy (roles)
    "iam.googleapis.com",                 # service accounts + keys
]


def enable_api(credentials, project_id: str, service: str,
               timeout_seconds: int = 300, poll_every: int = 5) -> None:
    usage = authed_service(credentials, "serviceusage", "v1")
    usage.services().enable(
        name=f"projects/{project_id}/services/{service}", body={}
    ).execute()
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        state = usage.services().get(
            name=f"projects/{project_id}/services/{service}"
        ).execute().get("state")
        if state == "ENABLED":
            return
        if state == "DISABLED":
            raise RuntimeError(f"{service} could not be enabled (state DISABLED)")
        time.sleep(poll_every)
    raise TimeoutError(f"{service} did not reach ENABLED within {timeout_seconds}s")


def enable_gemini_apis(credentials, project_id: str) -> list[str]:
    # Speed: enable the 4 APIs in parallel — they are independent.
    # Sequential enable + poll was ~4x the time of one API.
    with ThreadPoolExecutor(max_workers=len(APIS)) as pool:
        futures = [pool.submit(enable_api, credentials, project_id, s) for s in APIS]
        for f in futures:
            f.result()
    return list(APIS)
