"""Create a new Google Cloud project from the website.

POST /api/projects -> create_project(credentials, name)
- Project ID is generated: "gemini-" + 6 random lowercase letters/digits.
  Project IDs must be globally unique, 6-30 chars, lowercase.
- Creation is a long-running operation: poll operations.get until done
  (up to ~2 minutes).
- If the account has an organisation, the project is created under it
  (parent taken from the user's first existing project, if any).
- Billing: tries to link the user's first open billing account
  (usually the $300 trial account) via the Cloud Billing API.
  If that fails (no billing permission / no account), the project is
  still returned — the user can link billing in the Console, or the
  extraction will report the billing error clearly.
"""
import re
import secrets
import string
import time

from .helpers import authed_service


def _new_project_id() -> str:
    alphabet = string.ascii_lowercase + string.digits
    return "gemini-" + "".join(secrets.choice(alphabet) for _ in range(6))


def _slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    return slug[:20] or "gemini"


def _link_billing(credentials, project_id: str) -> str | None:
    """Link first open billing account. Returns account name or None."""
    try:
        billing = authed_service(credentials, "cloudbilling", "v1")
        accounts = billing.billingAccounts().list(pageSize=20).execute().get("billingAccounts", [])
        open_accounts = [a for a in accounts if a.get("open")]
        if not open_accounts:
            return None
        # Prefer a trial account if its name says so, else the first open one.
        chosen = next((a for a in open_accounts if "trial" in (a.get("displayName") or "").lower()), open_accounts[0])
        billing.projects().updateBillingInfo(
            name=f"projects/{project_id}",
            body={"billingAccountName": chosen["name"]}).execute()
        return chosen["name"]
    except Exception:
        return None


def create_project(credentials, name: str = "") -> dict:
    crm = authed_service(credentials, "cloudresourcemanager", "v1")
    project_id = _new_project_id()
    display_name = (name or "").strip() or f"Gemini Keys {project_id}"

    # Parent organisation, if the user already has a project under one.
    parent = None
    try:
        existing = crm.projects().list(pageSize=1).execute().get("projects", [])
        if existing:
            proj = crm.projects().get(projectId=existing[0]["projectId"]).execute()
            p = proj.get("parent") or {}
            if p.get("type") == "organization" and p.get("id"):
                parent = {"type": "organization", "resourceId": p["id"]}
    except Exception:
        parent = None

    body: dict = {"projectId": project_id, "name": display_name}
    if parent:
        body["parent"] = parent

    op = crm.projects().create(body=body).execute()
    op_name = op.get("name", "")
    deadline = time.time() + 120
    while time.time() < deadline:
        done_op = crm.operations().get(name=op_name).execute()
        if done_op.get("done"):
            if done_op.get("error"):
                raise RuntimeError(f"Project creation failed: {done_op['error']}")
            break
        time.sleep(5)
    else:
        raise TimeoutError("Project creation did not finish within 2 minutes")

    billing = _link_billing(credentials, project_id)
    return {"projectId": project_id, "name": display_name, "billing_linked": billing is not None}
