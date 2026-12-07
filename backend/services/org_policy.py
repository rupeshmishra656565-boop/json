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


def _policy_body(project_id: str) -> dict:
    # A boolean policy with enforced=False = "Off" in the console.
    return {
        "name": f"projects/{project_id}/policies/{POLICY_NAME}",
        "spec": {
            # Boolean policy: enforce=False is "Off" in the console.
            # (Must be a JSON boolean, not the string "false".)
            "rules": [{"enforce": False}],
            "inheritFromParent": False,
        },
    }


def disable_key_creation_policy(credentials, project_id: str) -> str:
    """Returns 'updated' | 'created' | 'skipped-no-org' | 'skipped-no-permission'."""
    org = authed_service(credentials, "orgpolicy", "v2")
    parent = f"projects/{project_id}"
    try:
        existing = org.projects().policies().get(
            name=f"{parent}/policies/{POLICY_NAME}").execute()
    except HttpError as e:
        if _is_not_found(e):
            existing = None
        elif _status(e) in (403, 400):
            # No org attached, or no policyAdmin on the org — nothing to fix.
            return "skipped-no-org"
        else:
            # NOTE: the bare `raise` must be under `else:` — a bare
            # `raise` after the if/elif runs even when 404 was handled
            # above, which made every missing-policy GET fail the job.
            raise
    try:
        if existing:
            try:
                org.projects().policies().patch(
                    name=f"{parent}/policies/{POLICY_NAME}",
                    updateMask="spec",
                    body=_policy_body(project_id)).execute()
            except HttpError as e:
                if _is_not_found(e):
                    # Policy vanished between GET and PATCH — create it.
                    org.projects().policies().create(
                        parent=parent, body=_policy_body(project_id)).execute()
                    return "created"
                raise
            return "updated"
        org.projects().policies().create(
            parent=parent, body=_policy_body(project_id)).execute()
        return "created"
    except HttpError as e:
        if _status(e) == 403:
            return "skipped-no-permission"
        raise
