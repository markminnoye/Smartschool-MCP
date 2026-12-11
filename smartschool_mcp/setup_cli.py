"""``smartschool-mcp setup``: save Smartschool credentials from a terminal.

For clients that cannot show the ChatGPT setup form (the Codex view of
ChatGPT Desktop, Cursor, ...). The password and verification value are read
without echo and go straight to the OS credential store; nothing is printed
back and no file is written.
"""

from __future__ import annotations

import getpass
from collections.abc import Callable

from smartschool_mcp.credential_store import (
    CredentialStoreError,
    StoredCredentials,
    save_credentials,
)
from smartschool_mcp.settings import SettingsError, school_host, verification_answer


def run_setup(
    ask: Callable[[str], str] = input,
    ask_secret: Callable[[str], str] = getpass.getpass,
    say: Callable[[str], None] = print,
) -> int:
    """Ask for the four settings, save them and return an exit code."""
    say("Smartschool instellen. Je gegevens worden in de sleutelhanger bewaard.")
    try:
        school = school_host(ask("Schooladres (bv. mijnschool.smartschool.be): "))
        username = ask("Gebruikersnaam: ").strip()
        password = ask_secret("Wachtwoord (onzichtbaar): ")
        verification = verification_answer(
            ask_secret("Geboortedatum (dd-mm-jjjj) of 2FA-geheim (onzichtbaar): ")
        )
    except (KeyboardInterrupt, EOFError):
        say("\nGeannuleerd; er is niets opgeslagen.")
        return 1
    except SettingsError as exc:
        say(f"Niet opgeslagen: {exc}")
        return 1
    if not username or not password or not verification:
        say("Niet opgeslagen: alle velden zijn verplicht.")
        return 1

    values: StoredCredentials = {
        "username": username,
        "password": password,
        "main_url": school,
        "mfa": verification,
    }
    try:
        save_credentials(values)
    except CredentialStoreError:
        say("Niet opgeslagen: er is geen ondersteunde OS-sleutelhanger beschikbaar.")
        return 1
    say(
        f"Opgeslagen voor {username} op {school}. "
        "Start een nieuwe chat om Smartschool te gebruiken."
    )
    return 0
