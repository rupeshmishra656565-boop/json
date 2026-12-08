"""Step A — enable the Gemini APIs.

Service Usage API: services.enable, then poll services.get until the
state is ENABLED. This is the console's "Create Gemini API -> Enable
API" step — and, like the console's "Ready to build? Enable APIs"
button on the Agent Platform API-keys page, it enables ALL the APIs
required for agent development, not just Gemini itself.

That console button enables (from Google's docs and the Enable APIs
modal): Agent Platform, Gemini API, Agent Identity, Agent Registry,
App Hub, Cloud Trace, Compute Engine, Cloud Run, Cloud Storage,
Discovery Engine and Dialogflow — plus the APIs extraction itself
needs (Cloud Resource Manager, IAM, Service Usage).

The core 4 must succeed or the job fails. The extra agent APIs are
best-effort: if one is not available on a trial project, it is logged
and the job continues — the Gemini keys still work.
"""
import time

from .helpers import authed_service

# Core: the Gemini keys are used with these, plus the APIs the
# extraction itself needs.
CORE_APIS = [
    "aiplatform.googleapis.com",          # Vertex AI / Agent Platform
    "generativelanguage.googleapis.com",  # Gemini API
    "cloudresourcemanager.googleapis.com",  # project IAM policy (roles)
    "iam.googleapis.com",                 # service accounts + keys
]

# The rest of the console's "Enable all APIs for agent development" set.
AGENT_APIS = [
    "agentidentity.googleapis.com",       # Agent Identity API
    "agentregistry.googleapis.com",       # Agent Registry API
    "apphub.googleapis.com",              # App Hub API
    "cloudtrace.googleapis.com",          # Cloud Trace API
    "compute.googleapis.com",             # Compute Engine API
    "run.googleapis.com",                 # Cloud Run Admin API
    "storage.googleapis.com",             # Cloud Storage API
    "discoveryengine.googleapis.com",     # Discovery Engine API
    "dialogflow.googleapis.com",          # Dialogflow API
    "serviceusage.googleapis.com",        # Service Usage API
]

# Backwards-compatible full list.
APIS = CORE_APIS + AGENT_APIS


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


def enable_gemini_apis(credentials, project_id: str, on_progress=None) -> list[str]:
    enabled = []
    for service in CORE_APIS:
        enable_api(credentials, project_id, service)
        enabled.append(service)
    for service in AGENT_APIS:
        try:
            enable_api(credentials, project_id, service)
            enabled.append(service)
        except Exception as e:
            # Best-effort only — log and continue, do not fail the job.
            if on_progress:
                on_progress(f"Agent API {service} could not be enabled ({e}) — continuing.")
    return enabled
