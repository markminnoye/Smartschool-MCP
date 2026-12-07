"""Check and tidy the Smartschool settings before anything is sent.

A typo in the school address or the verification answer used to cost a real
login attempt, and Smartschool locks an account after a few failed ones. These
checks run first and say which setting to fix. They never echo the password or
the verification answer.
"""

from __future__ import annotations

import logging
import os
import re
import stat
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from smartschool import AppCredentials

SCHOOL_SUFFIX = ".smartschool.be"

CREDENTIAL_NAMES = (
    "SMARTSCHOOL_USERNAME",
    "SMARTSCHOOL_PASSWORD",
    "SMARTSCHOOL_MAIN_URL",
    "SMARTSCHOOL_MFA",
)

# Agent plugins (Codex, Cursor, ...) may not pass secrets through the MCP
# config, and some clients do not forward the user's environment to a stdio
# server. Those installs keep the four settings in this file instead.
CREDENTIALS_FILE_ENV = "SMARTSCHOOL_CREDENTIALS_FILE"
DEFAULT_CREDENTIALS_FILE = Path("~/.config/smartschool-mcp/credentials.env")

_logger = logging.getLogger(__name__)

_LABEL_RE = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_ISO_DATE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
# Belgian notation puts the day first: 4/3/2012, 04-03-2012, 04.03.2012.
_DAY_FIRST_RE = re.compile(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})")
_TOTP_SECRET_RE = re.compile(r"[A-Z2-7]{16,}=*")


class SettingsError(ValueError):
    """A Smartschool setting cannot be used; nothing was sent."""


def school_host(raw: str) -> str:
    """``SMARTSCHOOL_MAIN_URL`` as a bare host (``myschool.smartschool.be``).

    Spaces, a scheme and a path are dropped; a bare subdomain such as
    ``myschool`` gets ``.smartschool.be`` added.
    """
    text = re.sub(r"\s+", "", raw).lower()
    if "://" not in text:
        text = f"https://{text}"
    try:
        parts = urlsplit(text)
        host = (parts.hostname or "").strip(".")
        port = parts.port
    except ValueError:
        host, port = "", None
    if host and "." not in host:
        host += SCHOOL_SUFFIX
    labels = host.split(".")
    if len(labels) < 2 or not all(_LABEL_RE.fullmatch(label) for label in labels):
        raise SettingsError(
            "SMARTSCHOOL_MAIN_URL must be your school's Smartschool address, "
            f"e.g. myschool{SCHOOL_SUFFIX} (got {raw!r})"
        )
    return f"{host}:{port}" if port else host


def verification_answer(raw: str) -> str:
    """``SMARTSCHOOL_MFA`` as Smartschool expects it.

    A birth date becomes ``YYYY-MM-DD`` (day-first ``04/03/2012`` is accepted);
    a 2FA (TOTP) secret is kept, without spaces, in capitals.
    """
    text = raw.strip()
    iso = _ISO_DATE_RE.fullmatch(text)
    day_first = _DAY_FIRST_RE.fullmatch(text)
    if iso or day_first:
        if iso:
            year, month, day = (int(part) for part in iso.groups())
        else:
            assert day_first is not None
            day, month, year = (int(part) for part in day_first.groups())
        try:
            return date(year, month, day).isoformat()
        except ValueError:
            pass
    else:
        secret = re.sub(r"\s+", "", text).upper()
        if _TOTP_SECRET_RE.fullmatch(secret):
            return secret
    raise SettingsError(
        "SMARTSCHOOL_MFA must be the birth date Smartschool asks for, as "
        "dd-mm-yyyy (or YYYY-MM-DD), or a 2FA (TOTP) secret"
    )


def credentials_file() -> Path:
    """Where the credentials file is looked for (it need not exist)."""
    raw = os.environ.get(CREDENTIALS_FILE_ENV, "").strip()
    return Path(raw).expanduser() if raw else DEFAULT_CREDENTIALS_FILE.expanduser()


def _strip_quotes(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value


def read_credentials_file(path: Path) -> dict[str, str]:
    """``KEY=VALUE`` lines of *path* for the four ``SMARTSCHOOL_*`` settings.

    Blank lines, ``#`` comments and an ``export`` prefix are allowed; other
    keys are ignored. A missing file gives an empty mapping.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    except OSError as exc:
        raise SettingsError(f"Cannot read {path}: {exc.strerror}") from None
    try:
        mode = path.stat().st_mode
    except OSError:
        mode = 0
    if mode & (stat.S_IRGRP | stat.S_IROTH):
        _logger.warning(
            "%s holds your Smartschool password and others can read it; "
            "run: chmod 600 %s",
            path,
            path,
        )
    values: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.removeprefix("export ").strip()
        if key in CREDENTIAL_NAMES:
            values[key] = _strip_quotes(value.strip())
    return values


def _is_set(value: str) -> bool:
    """False for an empty value and for a placeholder a client left as is.

    Claude Code puts ``${user_config.school}`` in the environment literally
    when the user left that option empty and keeps the settings in the file.
    """
    text = value.strip()
    return bool(text) and not (text.startswith("${") and text.endswith("}"))


def env_credentials() -> AppCredentials:
    """Credentials from the ``SMARTSCHOOL_*`` settings, checked and tidied.

    Each setting comes from the environment, or else from the credentials
    file (``SMARTSCHOOL_CREDENTIALS_FILE``, by default
    ``~/.config/smartschool-mcp/credentials.env``).
    """
    from_env = {name: os.environ.get(name, "") for name in CREDENTIAL_NAMES}
    from_file: dict[str, str] = {}
    if not all(_is_set(value) for value in from_env.values()):
        from_file = read_credentials_file(credentials_file())
    values = {
        name: from_env[name] if _is_set(from_env[name]) else from_file.get(name, "")
        for name in CREDENTIAL_NAMES
    }
    missing = [name for name, value in values.items() if not _is_set(value)]
    if missing:
        raise SettingsError(
            f"Missing Smartschool settings: {', '.join(missing)} "
            f"(set them in the environment or in {credentials_file()})"
        )
    return AppCredentials(
        username=values["SMARTSCHOOL_USERNAME"].strip(),
        password=values["SMARTSCHOOL_PASSWORD"],
        main_url=school_host(values["SMARTSCHOOL_MAIN_URL"]),
        mfa=verification_answer(values["SMARTSCHOOL_MFA"]),
    )
