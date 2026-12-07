"""Step E — add the 3 roles to a service account.

Cloud Resource Manager projects.setIamPolicy
(get -> modify bindings -> set, keeping the etag).

NOTE: getIamPolicy / setIamPolicy for a *project* live on the
Cloud Resource Manager API ("cloudresourcemanager", "v1"), NOT on the
IAM API ("iam", "v1"). The IAM API has serviceAccounts() but no
projects().getIamPolicy() — calling it there raises:
  'Resource' object has no attribute 'getIamPolicy'

NOTE 2: CRM v1 path is v1/projects/{resource}:getIamPolicy, where
{resource} is just the project ID (e.g. "my-project-id") — NOT
"projects/<id>". Passing "projects/<id>" makes the URL
.../v1/projects/projects%2F<id>:getIamPolicy and Google returns 400.

NOTE 3: a service account created seconds ago may not be visible to
the IAM policy system yet. setIamPolicy then fails with 400
"Service account ... does not exist." — that is propagation delay,
not a wrong email. So setIamPolicy retries for up to ~3 minutes,
re-fetching the policy (fresh etag) on each attempt.

Roles, exactly as in the brief:
- Agent Platform Administrator  -> roles/aiplatform.admin
- Service Usage Consumer       -> roles/serviceusage.serviceUsageConsumer
- Service Account User         -> roles/iam.serviceAccountUser
"""
import time

from googleapiclient.errors import HttpError

from .helpers import authed_service

ROLES = [
    "roles/aiplatform.admin",
    "roles/serviceusage.serviceUsageConsumer",
    "roles/iam.serviceAccountUser",
]


def _add_member_to_bindings(bindings: list, role: str, member: str) -> None:
    binding = next((b for b in bindings if b.get("role") == role), None)
    if binding is None:
        bindings.append({"role": role, "members": [member]})
    elif member not in binding.get("members", []):
        binding["members"].append(member)


def add_roles(credentials, project_id: str, sa_email: str,
              roles: list[str] | None = None,
              attempts: int = 18, wait_seconds: int = 10) -> None:
    roles = roles or ROLES
    crm = authed_service(credentials, "cloudresourcemanager", "v1")
    # CRM v1 path is v1/projects/{resource}:getIamPolicy, where {resource}
    # is just the project ID (e.g. "my-project-id") — NOT "projects/<id>".
    resource = project_id
    member = f"serviceAccount:{sa_email}"

    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            policy = crm.projects().getIamPolicy(
                resource=resource, body={}).execute()
            bindings = policy.get("bindings", [])
            for role in roles:
                _add_member_to_bindings(bindings, role, member)
            policy["bindings"] = bindings
            crm.projects().setIamPolicy(
                resource=resource, body={"policy": policy}).execute()
            return
        except HttpError as e:
            last_error = e
            status = int(getattr(e.resp, "status", 0) or 0)
            body = (e.content or b"").decode("utf-8", "ignore")
            not_propagated_yet = status == 400 and "does not exist" in body
            if not not_propagated_yet or attempt == attempts:
                raise
            # Service account not visible to IAM yet — wait and retry
            # with a fresh policy/etag.
            time.sleep(wait_seconds)
    raise RuntimeError(
        f"could not add roles to {sa_email} after {attempts} attempts"
    ) from last_error
