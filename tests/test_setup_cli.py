"""``smartschool-mcp setup`` saves credentials without echoing secrets."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from smartschool_mcp import setup_cli
from smartschool_mcp.credential_store import CredentialStoreError, StoredCredentials


def _answers(*values: str) -> object:
    it: Iterator[str] = iter(values)
    return lambda _prompt: next(it)


def test_setup_saves_normalised_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    saved: list[StoredCredentials] = []
    monkeypatch.setattr(setup_cli, "save_credentials", saved.append)
    out: list[str] = []

    code = setup_cli.run_setup(
        ask=_answers("https://MijnSchool.smartschool.be/", " jan "),  # type: ignore[arg-type]
        ask_secret=_answers("geheim-wachtwoord", "04-03-2012"),  # type: ignore[arg-type]
        say=out.append,
    )

    assert code == 0
    assert saved == [
        {
            "username": "jan",
            "password": "geheim-wachtwoord",
            "main_url": "mijnschool.smartschool.be",
            "mfa": "2012-03-04",
        }
    ]
    assert not any("geheim-wachtwoord" in line for line in out)


def test_setup_refuses_a_bad_birth_date(monkeypatch: pytest.MonkeyPatch) -> None:
    saved: list[StoredCredentials] = []
    monkeypatch.setattr(setup_cli, "save_credentials", saved.append)

    code = setup_cli.run_setup(
        ask=_answers("mijnschool", "jan"),  # type: ignore[arg-type]
        ask_secret=_answers("pw", "31-02-2012"),  # type: ignore[arg-type]
        say=lambda _line: None,
    )

    assert code == 1
    assert saved == []


def test_setup_reports_a_missing_keychain(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(_values: StoredCredentials) -> None:
        raise CredentialStoreError("none")

    monkeypatch.setattr(setup_cli, "save_credentials", fail)
    out: list[str] = []

    code = setup_cli.run_setup(
        ask=_answers("mijnschool", "jan"),  # type: ignore[arg-type]
        ask_secret=_answers("pw", "2012-03-04"),  # type: ignore[arg-type]
        say=out.append,
    )

    assert code == 1
    assert "sleutelhanger" in out[-1]


def test_main_dispatches_setup(monkeypatch: pytest.MonkeyPatch) -> None:
    import smartschool_mcp.__main__ as entry

    monkeypatch.setattr("sys.argv", ["smartschool-mcp", "setup"])
    monkeypatch.setattr(setup_cli, "run_setup", lambda: 0)

    with pytest.raises(SystemExit) as exc:
        entry.main()

    assert exc.value.code == 0


def test_setup_can_be_cancelled(monkeypatch: pytest.MonkeyPatch) -> None:
    def cancel(_prompt: str) -> str:
        raise KeyboardInterrupt

    monkeypatch.setattr(setup_cli, "save_credentials", pytest.fail)
    out: list[str] = []

    assert setup_cli.run_setup(ask=cancel, ask_secret=cancel, say=out.append) == 1
    assert "Geannuleerd" in out[-1]


def test_setup_reports_a_bad_school_address(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(setup_cli, "save_credentials", pytest.fail)
    out: list[str] = []

    code = setup_cli.run_setup(
        ask=_answers("", "jan"),  # type: ignore[arg-type]
        ask_secret=_answers("geheim", "04-03-2012"),  # type: ignore[arg-type]
        say=out.append,
    )

    assert code == 1
    assert out[-1].startswith("Niet opgeslagen")


def test_setup_needs_every_field(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(setup_cli, "save_credentials", pytest.fail)
    out: list[str] = []

    code = setup_cli.run_setup(
        ask=_answers("mijnschool.smartschool.be", "  "),  # type: ignore[arg-type]
        ask_secret=_answers("geheim", "04-03-2012"),  # type: ignore[arg-type]
        say=out.append,
    )

    assert code == 1
    assert "verplicht" in out[-1]
