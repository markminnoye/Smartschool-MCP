"""Credentials saved by the setup form live in the OS keychain.

The ``memory_keyring`` fixture in conftest.py stands in for the keychain.
"""

from __future__ import annotations

import json
from typing import Any

import keyring
import pytest

from smartschool_mcp import credential_store, server, settings
from smartschool_mcp.credential_store import (
    ACCOUNT_NAME,
    SERVICE_NAME,
    CredentialStoreError,
    StoredCredentials,
)
from smartschool_mcp.settings import SettingsError

VALUES: StoredCredentials = {
    "username": "jan",
    "password": "geheim",
    "main_url": "mijnschool.smartschool.be",
    "mfa": "2012-03-04",
}


def _locked(*_args: str) -> None:
    raise RuntimeError("keychain locked")


def test_saved_credentials_load_back(memory_keyring: Any) -> None:
    credential_store.save_credentials(VALUES)

    assert credential_store.load_credentials() == VALUES


def test_nothing_saved_loads_as_none(memory_keyring: Any) -> None:
    assert credential_store.load_credentials() is None


@pytest.mark.parametrize(
    "raw",
    ["not json", "[]", json.dumps({**VALUES, "password": ""})],
)
def test_a_damaged_record_is_an_error(memory_keyring: Any, raw: str) -> None:
    memory_keyring.set_password(SERVICE_NAME, ACCOUNT_NAME, raw)

    with pytest.raises(CredentialStoreError, match="invalid"):
        credential_store.load_credentials()


def test_an_unusable_keychain_is_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(keyring, "get_password", _locked)
    monkeypatch.setattr(keyring, "set_password", _locked)

    with pytest.raises(CredentialStoreError, match="unavailable"):
        credential_store.load_credentials()
    with pytest.raises(CredentialStoreError, match="could not save"):
        credential_store.save_credentials(VALUES)


def test_an_insecure_keychain_is_refused(
    memory_keyring: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(memory_keyring, "priority", 0)

    with pytest.raises(CredentialStoreError, match="No secure"):
        credential_store.save_credentials(VALUES)
    assert memory_keyring.values == {}


def test_saved_credentials_come_before_the_environment(memory_keyring: Any) -> None:
    credential_store.save_credentials(VALUES)

    creds = settings.configured_credentials(fallback=pytest.fail)

    assert creds.username == "jan"
    assert creds.main_url == "mijnschool.smartschool.be"
    assert creds.mfa == "2012-03-04"


def test_an_unusable_keychain_falls_back_to_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken() -> None:
        raise CredentialStoreError("unavailable")

    monkeypatch.setattr(credential_store, "load_credentials", broken)
    sentinel = object()

    assert settings.configured_credentials(fallback=lambda: sentinel) is sentinel  # type: ignore[arg-type,return-value]


def test_setup_tool_only_opens_the_form() -> None:
    assert "formulier" in server.setup_smartschool()


def test_the_form_saves_normalised_credentials(memory_keyring: Any) -> None:
    message = server.save_smartschool_credentials(
        "https://MijnSchool.smartschool.be/", " jan ", "geheim", "04-03-2012"
    )

    assert "opgeslagen" in message
    assert credential_store.load_credentials() == VALUES


@pytest.mark.parametrize(
    ("username", "password", "error"),
    [("jan", "", "wachtwoord"), ("  ", "geheim", "gebruikersnaam")],
)
def test_the_form_refuses_empty_fields(
    memory_keyring: Any, username: str, password: str, error: str
) -> None:
    with pytest.raises(ValueError, match=error):
        server.save_smartschool_credentials(
            "mijnschool.smartschool.be", username, password, "04-03-2012"
        )
    assert memory_keyring.values == {}


def test_the_form_reports_an_unusable_keychain(
    memory_keyring: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(memory_keyring, "priority", 0)

    with pytest.raises(ValueError, match="Opslaan mislukt"):
        server.save_smartschool_credentials(
            "mijnschool.smartschool.be", "jan", "geheim", "04-03-2012"
        )


def test_the_form_rejects_a_bad_school_address(memory_keyring: Any) -> None:
    with pytest.raises(SettingsError):
        server.save_smartschool_credentials("", "jan", "geheim", "04-03-2012")
