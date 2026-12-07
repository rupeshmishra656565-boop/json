"""Step E — add the 3 roles to a service account.

IAM projects.setIamPolicy (get -> modify bindings -> set, keeping the etag).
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
    iam = authed_service(credentials, "iam", "v1")
    resource = f"projects/{project_id}"
    policy = iam.projects().getIamPolicy(resource=resource, body={}).execute()
    bindings = policy.get("bindings", [])
    member = f"serviceAccount:{sa_email}"
    for role in roles:
        binding = next((b for b in bindings if b.get("role") == role), None)
        if binding is None:
            bindings.append({"role": role, "members": [member]})
        elif member not in binding.get("members", []):
            binding["members"].append(member)
    policy["bindings"] = bindings
    iam.projects().setIamPolicy(
        resource=resource, body={"policy": policy}).execute()
