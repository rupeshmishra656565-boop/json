"""Step E — add the 3 roles to a service account.

Cloud Resource Manager projects.setIamPolicy
(get -> modify bindings -> set, keeping the etag).

NOTE: getIamPolicy / setIamPolicy for a *project* live on the
Cloud Resource Manager API ("cloudresourcemanager", "v1"), NOT on the
IAM API ("iam", "v1"). The IAM API has serviceAccounts() but no
projects().getIamPolicy() — calling it there raises:
  'Resource' object has no attribute 'getIamPolicy'

Roles, exactly as in the brief:
- Agent Platform Administrator  -> roles/aiplatform.admin
- Service Usage Consumer       -> roles/serviceusage.serviceUsageConsumer
- Service Account User         -> roles/iam.serviceAccountUser
"""
from .helpers import authed_service

ROLES = [
    "roles/aiplatform.admin",
    "roles/serviceusage.serviceUsageConsumer",
    "roles/iam.serviceAccountUser",
]


def add_roles(credentials, project_id: str, sa_email: str,
              roles: list[str] | None = None) -> None:
    roles = roles or ROLES
    crm = authed_service(credentials, "cloudresourcemanager", "v1")
    # CRM v1 path is v1/projects/{resource}:getIamPolicy, where {resource}
    # is just the project ID (e.g. "my-project-id") — NOT "projects/<id>".
    # Passing "projects/<id>" makes the URL
    # .../v1/projects/projects%2F<id>:getIamPolicy and Google returns 400
    # "Request contains an invalid argument."
    resource = project_id
    policy = crm.projects().getIamPolicy(resource=resource, body={}).execute()
    bindings = policy.get("bindings", [])
    member = f"serviceAccount:{sa_email}"
    for role in roles:
        binding = next((b for b in bindings if b.get("role") == role), None)
        if binding is None:
            bindings.append({"role": role, "members": [member]})
        elif member not in binding.get("members", []):
            binding["members"].append(member)
    policy["bindings"] = bindings
    crm.projects().setIamPolicy(
        resource=resource, body={"policy": policy}).execute()
