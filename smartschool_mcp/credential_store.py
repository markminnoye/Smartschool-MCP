"""Store Smartschool credentials in the operating system credential store."""

from __future__ import annotations

import json
from typing import TypedDict

import keyring

SERVICE_NAME = "Smartschool MCP"
ACCOUNT_NAME = "credentials"


class StoredCredentials(TypedDict):
    username: str
    password: str
    main_url: str
    mfa: str


class CredentialStoreError(RuntimeError):
    """The platform's secure credential store could not be used."""


def load_credentials() -> StoredCredentials | None:
    try:
        raw = keyring.get_password(SERVICE_NAME, ACCOUNT_NAME)
    except Exception as exc:
        raise CredentialStoreError("The OS credential store is unavailable") from exc
    if raw is None:
        return None
    try:
        data = json.loads(raw)
        fields = ("username", "password", "main_url", "mfa")
        if not isinstance(data, dict) or any(
            not isinstance(data.get(field), str) or not data[field] for field in fields
        ):
            raise ValueError("Stored credential record is incomplete")
        return {field: data[field] for field in fields}  # type: ignore[return-value]
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise CredentialStoreError(
            "Stored Smartschool credentials are invalid"
        ) from exc


def save_credentials(credentials: StoredCredentials) -> None:
    try:
        backend = keyring.get_keyring()
        if getattr(backend, "priority", 0) <= 0:
            raise CredentialStoreError("No secure OS credential store is available")
        keyring.set_password(
            SERVICE_NAME,
            ACCOUNT_NAME,
            json.dumps(credentials, ensure_ascii=False),
        )
    except CredentialStoreError:
        raise
    except Exception as exc:
        raise CredentialStoreError(
            "The OS credential store could not save credentials"
        ) from exc
