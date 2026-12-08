"""Step C — fix the org policies that block Gemini / service account keys.

Console path this replaces, for EACH policy below: IAM & Admin >
Organization policies > search the policy name > active policy >
Manage policy > (Fix Access / Grant Access if offered) >
Manage policy > Override parent's policy > Add a rule >
Enforcement: Off > Done > Set policy.

Policies fixed here (all boolean, set to Off / Override, on BOTH
project and organisation):
  1. Disable service account key creation
     - legacy:  iam.disableServiceAccountKeyCreation
     - managed: iam.managed.disableServiceAccountKeyCreation
       (enforced by default on organisations created on/after 3 May 2024)
  2. Block service account API key bindings
     - managed: iam.managed.disableServiceAccountApiKeyCreation
       (search "apikey" / "Block service" in Organization policies —
        this is the one that blocks Gemini API keys bound to a
        service account; without it off, the Gemini API key cannot
        be enabled/used)
  3. Disable service account creation
     - legacy:  iam.disableServiceAccountCreation
     - managed: iam.managed.disableServiceAccountCreation
  4. Disable service account key upload
     - legacy:  iam.disableServiceAccountKeyUpload
     - managed: iam.managed.disableServiceAccountKeyUpload

Notes:
- Needs role roles/orgpolicy.policyAdmin on the organisation
  (the job runner grants it first — auto Fix Access / Grant Access).
- If the project has NO organisation (plain free-trial project), there
  is no policy to fix — skip this step entirely.
- The change can take up to ~15 minutes to propagate. The job runner
  does not fail on that: key creation retries for up to 15 minutes.
"""
from googleapiclient.errors import HttpError

from .helpers import authed_service

# (constraint, display name) — every one set to enforce=False / Override.
CONSTRAINTS = [
    ("iam.disableServiceAccountKeyCreation", "Disable service account key creation"),
    ("iam.managed.disableServiceAccountKeyCreation", "Disable service account key creation (managed)"),
    ("iam.managed.disableServiceAccountApiKeyCreation", "Block service account API key bindings"),
    ("iam.managed.disableServiceAccountCreation", "Disable service account creation (managed)"),
    ("iam.disableServiceAccountCreation", "Disable service account creation"),
    ("iam.managed.disableServiceAccountKeyUpload", "Disable service account key upload (managed)"),
    ("iam.disableServiceAccountKeyUpload", "Disable service account key upload"),
]
# Backwards-compatible name for the original constraint.
CONSTRAINT = "iam.disableServiceAccountKeyCreation"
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


def _policy_body(parent_resource: str, constraint: str) -> dict:
    # A boolean policy with enforced=False = "Off" in the console.
    # inheritFromParent=False is "Override parent's policy" in the
    # console — the policy shows as Override, not "Inherit parent's
    # policy", with rule Enforcement: Off.
    # Org Policy v2 policy name is {parent}/policies/{constraint} —
    # exactly ONE segment after "policies/". The old value
    # "constraints/iam.disableServiceAccountKeyCreation" made the name
    # ".../policies/constraints/iam.disableServiceAccountKeyCreation",
    # which the API rejects: does not match
    # "^projects/[^/]+/policies/[^/]+$".
    return {
        "name": f"{parent_resource}/policies/{constraint}",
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


def _set_policy(policies, parent_resource: str, constraint: str) -> str:
    """GET then PATCH (if it exists) or CREATE (if 404) one policy.
    Returns 'updated' | 'created' | 'skipped'. Raises HttpError on
    other errors (caller decides whether to continue)."""
    name = f"{parent_resource}/policies/{constraint}"
    try:
        existing = policies.get(name=name).execute()
    except HttpError as e:
        if _is_not_found(e):
            existing = None
        elif _status(e) in (403, 400):
            return "skipped"
        else:
            raise
    if existing:
        try:
            policies.patch(
                name=name,
                # Org Policy v2: updateMask must be "policy.spec"
                # (not "spec") — "spec" gives 400 INVALID_UPDATE_MASK:
                # "update mask field must be empty, policy.spec,
                #  policy.dry_run_spec or *".
                updateMask="policy.spec",
                body=_policy_body(parent_resource, constraint)).execute()
        except HttpError as e:
            if _is_not_found(e):
                policies.create(
                    parent=parent_resource,
                    body=_policy_body(parent_resource, constraint)).execute()
                return "created"
            raise
        return "updated"
    policies.create(
        parent=parent_resource, body=_policy_body(parent_resource, constraint)).execute()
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


def disable_key_creation_policy(credentials, project_id: str, on_progress=None) -> str:
    """Set EVERY blocking org policy to Off (Override parent's policy,
    Enforcement: Off) on BOTH levels, so the console shows Override —
    not "Inherit parent's policy" — in both places:
      1. the project:  projects/<id>/policies/<constraint>
      2. the organisation (if any): organizations/<org>/policies/<constraint>
    One constraint failing (403 / not available on this org) does not
    stop the others — each is logged and the job continues.
    Returns 'updated' | 'created' | 'skipped-no-org' | 'skipped-no-permission'.
    The organisation step is best-effort: if it fails with 403 the
    project policy alone is usually enough, so the project result is
    returned instead of failing the job."""
    org = authed_service(credentials, "orgpolicy", "v2")
    project_parent = f"projects/{project_id}"
    org_id = _get_org_id(credentials, project_id)
    parents = [(project_parent, org.projects().policies())]
    if org_id:
        parents.append((f"organizations/{org_id}", org.organizations().policies()))

    fixed = 0
    any_permission_error = False
    for constraint, display in CONSTRAINTS:
        for parent_resource, policies in parents:
            try:
                result = _set_policy(policies, parent_resource, constraint)
            except HttpError as e:
                if _status(e) == 403:
                    any_permission_error = True
                    result = "skipped"
                else:
                    raise
            if result in ("updated", "created"):
                fixed += 1
                if on_progress:
                    level = "project" if parent_resource.startswith("projects/") else "organisation"
                    on_progress(f"Org policy fixed ({level}): {display} — Off (Override parent's policy).")
    if fixed:
        return "updated"
    if any_permission_error:
        return "skipped-no-permission"
    return "skipped-no-org"
