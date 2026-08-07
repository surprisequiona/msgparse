"""The one place in this package that sends data off the machine.

Isolated deliberately. Handing headers to the Microsoft Message Header Analyzer
means shipping internal hostnames, routing topology, internal IPs, and recipient
addresses to a third-party endpoint — which is the thing the Phase 2 local
analyzer exists to make unnecessary.

Keeping it in a single module means the Phase 3 web frontend can gate it behind
one config flag (`ALLOW_EXTERNAL_EGRESS`, default off) rather than hunting for
call sites. On the CLI it stays the operator's own call.
"""

import webbrowser

import pyperclip

MHA_SITE_URL = "https://mha.azurewebsites.net/"


def prompt_launch_site() -> bool:
    """Ask whether to copy headers and open the MHA site.

    Returns:
        True if the user opted in, False otherwise (including on EOF/interrupt)
    """
    try:
        choice = input("Copy headers & launch MHA site? (y/n): ").lower().strip()
        return choice in ["y", "yes"]
    except (EOFError, KeyboardInterrupt):
        return False


def send_to_mha(headers: str | None) -> None:
    """Copy headers to the clipboard and open the MHA site in a browser.

    Args:
        headers: The raw header block to place on the clipboard
    """
    pyperclip.copy(headers or "")
    webbrowser.open(MHA_SITE_URL)
