"""The job runner — the whole extraction, step by step.

Flow (matches the brief exactly):
  This is made for a $300 free-trial project — there is no billing /
  upgrade step at all. The job goes straight to the APIs.
  A  enable Gemini APIs     -> aiplatform + generativelanguage, poll to ENABLED
  B  org-policy fix         -> DisableServiceAccountKeyCreation OFF (once only;
                              skipped when there is no org / no permission)
  C+D+E  x3 service accounts, but only SA-1 does A+B; SA-2 and SA-3 do
         only create account -> add 3 roles -> create JSON key
  F  zip sa-1.json, sa-2.json, sa-3.json -> gemini-keys.zip

Progress is reported through ``on_progress(message)`` so the
frontend can show a live tracker. Google API calls are synchronous, so
the runner is executed in a thread (asyncio.to_thread from main.py).
"""
import time
from pathlib import Path

from services import enable_api, iam_roles, key_creator, org_policy, service_account
from services.zipper import delete_paths, make_zip, save_json
from utils.random_name import random_sa_name

TOTAL_STEPS = 3  # service accounts


class JobFailed(Exception):
    """A step failed with a user-facing message."""


def run_extraction(credentials: dict, project_id: str, tmp_dir: Path,
                   on_progress) -> Path:
    """Run the full job. Returns the zip path. Raises JobFailed."""
    tmp_dir = Path(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    job_dir = tmp_dir / f"{project_id}-{int(time.time())}"
    job_dir.mkdir(parents=True, exist_ok=True)

    def step(msg: str):
        on_progress(msg)

    # --- Step A: enable Gemini APIs --------------------------------------
    # Like the console's "Ready to build? Enable APIs" button: enables
    # Gemini + all Agent Platform APIs, not just the 4 core ones.
    step("Enabling Gemini APIs + Agent Platform APIs (like console Enable APIs)…")
    try:
        enabled_apis = enable_api.enable_gemini_apis(credentials, project_id, on_progress=step)
    except Exception as e:
        raise JobFailed(f"Could not enable Gemini APIs: {e}") from e
    step(f"Enabled: {', '.join(enabled_apis)}")

    # --- Step B0: auto Fix Access / Grant Access -------------------------
    # The blocking policy usually lives on the organisation, and setting
    # it needs roles/orgpolicy.policyAdmin. The console's "Fix Access"
    # grants that role to the signed-in user — do the same here first,
    # so the org-policy step below can override the parent policy.
    # If this grant fails (403), the policy step still tries anyway and
    # will report skipped-no-permission clearly.
    step("Org policy — Fix Access / Grant Access…")
    try:
        access = org_policy.ensure_org_policy_access(credentials, project_id)
        granted = []
        if access.get("granted_project"):
            granted.append("project")
        if access.get("granted_org"):
            granted.append(f"organisation {access.get('org_id')}")
        if granted:
            step(f"Org policy access granted on {', '.join(granted)} for {access.get('email')}.")
        elif access.get("error"):
            step(f"Org policy Grant Access did not change anything ({access.get('error')}) — trying org policy anyway.")
        else:
            step("Org policy access already granted — trying org policy.")
    except Exception as e:
        step(f"Org policy Grant Access failed ({e}) — trying org policy anyway.")

    # --- Step B: org policies (all of them) ------------------------------
    # Not just DisableServiceAccountKeyCreation — also the managed
    # version, Block service account API key bindings
    # (iam.managed.disableServiceAccountApiKeyCreation, search "apikey"),
    # Disable service account creation, and Disable service account
    # key upload. Each one: Fix Access, then Override parent's policy,
    # new rule, Enforcement Off — on project AND organisation.
    step("Checking org policies (key creation, API key bindings, SA creation, key upload)…")
    try:
        result = org_policy.disable_key_creation_policy(credentials, project_id, on_progress=step)
    except Exception as e:
        raise JobFailed(f"Could not update org policy: {e}") from e
    step({
        "updated": "Org policies updated — key creation and API key bindings allowed.",
        "created": "Org policies created — key creation and API key bindings allowed.",
        "skipped-no-org": "No organisation on this project — org-policy step skipped.",
        "skipped-no-permission": "No org-policy permission — step skipped; key creation may still be blocked.",
    }[result])

    # --- Steps C+D+E: 3 service accounts ---------------------------------
    json_paths: list[Path] = []
    for i in range(1, TOTAL_STEPS + 1):
        step(f"Creating service account {i} of {TOTAL_STEPS}…")
        sa_email = None
        for _attempt in range(5):  # random name collision -> retry with a new name
            account_id, display_name = random_sa_name()
            try:
                sa_email = service_account.create_service_account(
                    credentials, project_id, account_id, display_name)
                break
            except ValueError:
                continue
        if sa_email is None:
            raise JobFailed(f"Could not create service account {i} (name collisions)")
        step(f"Service account {i} created: {sa_email}")

        step(f"Adding 3 roles to service account {i}…")
        try:
            iam_roles.add_roles(credentials, project_id, sa_email)
        except Exception as e:
            raise JobFailed(f"Could not add roles to {sa_email}: {e}") from e

        step(f"Creating JSON key {i} of {TOTAL_STEPS}… (may wait while the org policy propagates)")
        try:
            key_data = key_creator.create_key_with_retry(credentials, sa_email)
        except Exception as e:
            raise JobFailed(f"Could not create key for {sa_email}: {e}") from e
        json_paths.append(save_json(key_data, job_dir / f"sa-{i}.json"))
        step(f"Key {i} saved.")

    # --- Step F: zip ------------------------------------------------------
    step("Zipping the 3 JSON files…")
    zip_path = make_zip(json_paths, job_dir / "gemini-keys.zip")
    step("Done — your zip is ready to download.")
    return zip_path


def cleanup_job_files(zip_path: Path, json_paths: list[Path]) -> None:
    """Delete the zip + JSONs after download / expiry. Call from main.py."""
    delete_paths([zip_path, *json_paths])
    try:
        zip_path.parent.rmdir()
    except OSError:
        pass
