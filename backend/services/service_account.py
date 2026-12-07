"""Step D — create a service account (IAM API)."""
from googleapiclient.errors import HttpError

from .helpers import authed_service


def create_service_account(credentials, project_id: str,
                           account_id: str, display_name: str) -> str:
    """Create the account. Returns its email, e.g. gemini-sa-abc123@proj.iam.gserviceaccount.com."""
    iam = authed_service(credentials, "iam", "v1")
    try:
        sa = iam.projects().serviceAccounts().create(
            name=f"projects/{project_id}",
            body={"accountId": account_id, "serviceAccount": {"displayName": display_name}},
        ).execute()
    except HttpError as e:
        if e.resp.status == 409:
            # Name already exists — caller generates a new random name and retries.
            raise ValueError(f"service account {account_id} already exists") from e
        raise
    return sa["email"]
