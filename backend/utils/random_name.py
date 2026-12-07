"""Random service-account names.

accountId rules (IAM API): 6-30 chars, lowercase letters, digits, hyphens,
must start with a letter. We generate e.g. ``gemini-sa-a1b2c3``.
"""
import random
import string

_PREFIX = "gemini-sa-"


def random_sa_name() -> tuple[str, str]:
    """Return (account_id, display_name)."""
    suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=6))
    account_id = f"{_PREFIX}{suffix}"
    return account_id, f"Gemini SA {suffix}"
