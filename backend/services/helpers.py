"""Shared helper: build a Google API client from the user's OAuth credentials.

google-api-python-client is synchronous, so the job runner calls these
functions from a thread (asyncio.to_thread) and keeps FastAPI responsive.
"""
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build


def make_credentials(creds_dict: dict) -> Credentials:
    return Credentials(
        token=creds_dict["token"],
        refresh_token=creds_dict.get("refresh_token"),
        token_uri=creds_dict["token_uri"],
        client_id=creds_dict["client_id"],
        client_secret=creds_dict["client_secret"],
        scopes=creds_dict.get("scopes"),
    )


def authed_service(creds_dict: dict, api: str, version: str, **kwargs):
    return build(api, version, credentials=make_credentials(creds_dict), **kwargs)
