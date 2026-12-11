"""
Shared pytest fixtures for the Smartschool MCP test suite.

All unit tests run without real Smartschool credentials.
The ``mock_session`` fixture patches the lazy ``_session()`` singleton so no
network connections are made during the test run.
"""

from __future__ import annotations

from collections.abc import Iterator
from unittest.mock import MagicMock, patch

import keyring
import pytest
from keyring.backend import KeyringBackend


class _MemoryKeyring(KeyringBackend):
    """A keyring that lives only for one test."""

    priority = 1  # type: ignore[assignment]

    def __init__(self) -> None:
        super().__init__()
        self.values: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, username: str) -> str | None:
        return self.values.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        self.values[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        self.values.pop((service, username), None)


@pytest.fixture(autouse=True)
def memory_keyring() -> Iterator[_MemoryKeyring]:
    """Keep every test away from the real OS keychain.

    Reading the user's saved Smartschool login from another Python makes
    macOS ask for the login password, once per test run.
    """
    previous = keyring.get_keyring()
    backend = _MemoryKeyring()
    keyring.set_keyring(backend)
    try:
        yield backend
    finally:
        keyring.set_keyring(previous)


@pytest.fixture(autouse=True)
def mock_session() -> MagicMock:
    """Replace the cached Smartschool session with a MagicMock.

    Applied automatically to every test in this suite.  Tests that need to
    configure specific return values can request this fixture explicitly.
    """
    mock = MagicMock()
    with patch("smartschool_mcp.server._session", return_value=mock):
        yield mock
