"""Step C — fix the DisableServiceAccountKeyCreation org policy (once only).

Console path this replaces: IAM & Admin > Organization policies >
search "DisableServiceAccountKeyCreation" > active policy >
Manage policy > Override parent's policy > Add a rule >
Enforcement: Off > Done > Set policy.

Notes from the earlier analysis:
- In organisations created on/after 3 May 2024 this constraint is
  enforced by default, which is why key creation is refused until it
  is turned off.
- Needs role roles/orgpolicy.policyAdmin on the organisation.
- If the project has NO organisation (plain free-trial project), there
  is no policy to fix — skip this step entirely.
- The change can take up to ~15 minutes to propagate. The job runner
  does not fail on that: key creation retries for up to 15 minutes.
"""
from googleapiclient.errors import HttpError

from .helpers import authed_service

CONSTRAINT = "iam.disableServiceAccountKeyCreation"
# Org Policy v2 policy name is projects/{project}/policies/{constraint}
# — exactly ONE segment after "policies/". The old value
# "constraints/iam.disableServiceAccountKeyCreation" made the name
# ".../policies/constraints/iam.disableServiceAccountKeyCreation", which
# the API rejects: does not match "^projects/[^/]+/policies/[^/]+$".
POLICY_NAME = CONSTRAINT


def _status(e: HttpError) -> int:
    """HttpError status, robust to int / str / missing resp."""
    try:
        return int(getattr(e.resp, "status", 0) or 0)
    except (TypeError, ValueError):
        return 0


def _is_not_found(e: HttpError) -> bool:
    # A project with no project-level policy yet returns 404
    # POLICY_NOT_FOUND on GET — that is normal, not a failure:
    # it just means we need to CREATE the policy, not PATCH it.
    # Check status (int or str) AND the error body, because some
    # client versions surface the status as a string.
    if _status(e) == 404:
        return True
    text = ""
    try:
        text = (e.content or b"").decode("utf-8", "ignore")
    except Exception:
        pass
    return "POLICY_NOT_FOUND" in text or "POLICY_NOT_FOUND" in str(e)


def _policy_body(parent_resource: str) -> dict:
    # A boolean policy with enforced=False = "Off" in the console.
    # inheritFromParent=False is "Override parent's policy" in the
    # console — the policy shows as Override, not "Inherit parent's
    # policy", with rule Enforcement: Off.
    return {
        "name": f"{parent_resource}/policies/{POLICY_NAME}",
        "spec": {
            # Boolean policy: enforce=False is "Off" in the console.
            # (Must be a JSON boolean, not the string "false".)
            "rules": [{"enforce": False}],
            "inheritFromParent": False,
        },
    }


def _get_org_id(credentials, project_id: str) -> str | None:
    """Parent organisation ID for a project, or None if there is none."""
    try:
        crm = authed_service(credentials, "cloudresourcemanager", "v1")
        project = crm.projects().get(projectId=project_id).execute()
        parent = project.get("parent") or {}
        if parent.get("type") == "organization" and parent.get("id"):
            return parent["id"]
    except Exception:
        pass
    return None


def _set_policy(policies, parent_resource: str) -> str:
    """GET then PATCH (if it exists) or CREATE (if 404) one policy.
    Returns 'updated' | 'created'. Raises HttpError on other errors."""
    try:
        existing = policies.get(
            name=f"{parent_resource}/policies/{POLICY_NAME}").execute()
    except HttpError as e:
        if _is_not_found(e):
            existing = None
        elif _status(e) in (403, 400):
            return "skipped-no-org"
        else:
            raise
    if existing:
        try:
            policies.patch(
                name=f"{parent_resource}/policies/{POLICY_NAME}",
                # Org Policy v2: updateMask must be "policy.spec"
                # (not "spec") — "spec" gives 400 INVALID_UPDATE_MASK:
                # "update mask field must be empty, policy.spec,
                #  policy.dry_run_spec or *".
                updateMask="policy.spec",
                body=_policy_body(parent_resource)).execute()
        except HttpError as e:
            if _is_not_found(e):
                policies.create(
                    parent=parent_resource,
                    body=_policy_body(parent_resource)).execute()
                return "created"
            raise
        return "updated"
    policies.create(
        parent=parent_resource, body=_policy_body(parent_resource)).execute()
    return "created"


POLICY_ADMIN_ROLE = "roles/orgpolicy.policyAdmin"


def _get_user_email(credentials) -> str | None:
    """Signed-in user's email, via the OAuth2 userinfo endpoint."""
    try:
        oauth = authed_service(credentials, "oauth2", "v2")
        return oauth.userinfo().get().execute().get("email")
    except Exception:
        return None


def _grant_role(policy: dict, role: str, member: str) -> bool:
    """Add member to a role binding in an IAM policy dict. True if changed."""
    bindings = policy.setdefault("bindings", [])
    binding = next((b for b in bindings if b.get("role") == role), None)
    if binding is None:
        bindings.append({"role": role, "members": [member]})
        return True
    if member not in binding.get("members", []):
        binding.setdefault("members", []).append(member)
        return True
    return False


def ensure_org_policy_access(credentials, project_id: str) -> dict:
    """Auto "Fix Access / Grant Access" — what the console does when you
    click Manage Policy on the ON policy, then Fix Access / Grant Access.

    The blocking policy usually lives on the *organisation* (the second
    policy in the console list, the one that is On), not on the project.
    Setting it needs roles/orgpolicy.policyAdmin. This grants that role
    to the signed-in user, first on the project, then on its parent
    organisation (if any), so the org-policy step that follows can
    override the parent policy and turn the constraint Off.

    Returns {"granted_project": bool, "granted_org": bool,
             "org_id": str|None, "email": str|None, "error": str|None}.
    A 403 here means the signed-in user cannot grant roles either —
    then the job continues and the org-policy step will report
    skipped-no-permission, and the user must do Fix Access by hand.
    """
    result: dict = {
        "granted_project": False, "granted_org": False,
        "org_id": None, "email": None, "error": None,
    }
    email = _get_user_email(credentials)
    if not email:
        result["error"] = "could not determine signed-in email"
        return result
    result["email"] = email
    member = f"user:{email}"
    crm = authed_service(credentials, "cloudresourcemanager", "v1")

    # 1. Grant on the project itself (CRM projects get/setIamPolicy:
    #    resource is just the project ID).
    try:
        policy = crm.projects().getIamPolicy(
            resource=project_id, body={}).execute()
        if _grant_role(policy, POLICY_ADMIN_ROLE, member):
            crm.projects().setIamPolicy(
                resource=project_id, body={"policy": policy}).execute()
            result["granted_project"] = True
    except Exception as e:
        result["error"] = f"project grant failed: {e}"

    # 2. Find the parent organisation and grant there too.
    #    CRM organisations get/setIamPolicy: resource is the full name
    #    "organizations/<id>" (path v1/{+resource}:getIamPolicy).
    try:
        project = crm.projects().get(projectId=project_id).execute()
        parent = project.get("parent") or {}
        if parent.get("type") == "organization" and parent.get("id"):
            org_id = parent["id"]
            result["org_id"] = org_id
            org_resource = f"organizations/{org_id}"
            policy = crm.organizations().getIamPolicy(
                resource=org_resource, body={}).execute()
            if _grant_role(policy, POLICY_ADMIN_ROLE, member):
                crm.organizations().setIamPolicy(
                    resource=org_resource, body={"policy": policy}).execute()
                result["granted_org"] = True
    except Exception as e:
        # Keep any project grant; org grant failing is not fatal —
        # the policy step below will try anyway and report clearly.
        if not result["error"]:
            result["error"] = f"org grant failed: {e}"
    return result


def disable_key_creation_policy(credentials, project_id: str) -> str:
    """Set DisableServiceAccountKeyCreation to Off (Override parent's
    policy, Enforcement: Off) on BOTH levels, so the console shows
    Override — not "Inherit parent's policy" — in both places:
      1. the project:  projects/<id>/policies/iam.disableServiceAccountKeyCreation
      2. the organisation (if any): organizations/<org>/policies/...
    Returns 'updated' | 'created' | 'skipped-no-org' | 'skipped-no-permission'.
    The organisation step is best-effort: if it fails with 403 the
    project policy alone is usually enough for key creation, so the
    project result is returned instead of failing the job."""
    org = authed_service(credentials, "orgpolicy", "v2")
    project_parent = f"projects/{project_id}"
    try:
        project_result = _set_policy(
            org.projects().policies(), project_parent)
    except HttpError as e:
        if _status(e) == 403:
            project_result = "skipped-no-permission"
        else:
            raise

    org_id = _get_org_id(credentials, project_id)
    org_result = None
    if org_id:
        try:
            org_result = _set_policy(
                org.organizations().policies(), f"organizations/{org_id}")
        except HttpError as e:
            if _status(e) != 403:
                raise
            # Org-level 403: project policy may still be enough.
            org_result = None

    if project_result in ("updated", "created"):
        return project_result
    if org_result in ("updated", "created"):
        return org_result
    return project_result
