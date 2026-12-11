"""Tests must not touch the real OS keychain (see conftest.memory_keyring)."""

from __future__ import annotations

import keyring


def test_tests_never_reach_the_os_keychain() -> None:
    assert type(keyring.get_keyring()).__name__ == "_MemoryKeyring"
