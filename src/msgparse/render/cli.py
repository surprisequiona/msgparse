"""Terminal renderers.

These take a `Message` and write to stdout. They are the terminal counterpart to
whatever the Phase 3 web frontend renders — both consume the same parse result,
neither is reachable from the model.

Render policy lives here, and the first rule of it is that nothing attacker-
authored reaches the terminal verbatim. Every field in a parsed message —
subject, sender, recipients, filenames, URLs, body — is written by the person
who sent the mail under analysis. `email.policy.default` decodes RFC 2047
encoded-words into arbitrary Unicode and does not strip control characters, so
an unsanitized Subject can carry `ESC[1A ESC[2K CR` and erase-and-rewrite lines
this tool already printed — forging, for example, the Sender an analyst sees.
For a phishing-triage tool, controlling what the analyst sees is the whole game.

This is the terminal sibling of the web frontend's unconditional URL-defanging
and no-HTML-rendering rules: not configurable, not a toggle.
"""

import re

from msgparse.model import Message

_LABEL_WIDTH = 15
_BODY_PREVIEW_CHARS = 200

# Single-line fields: escape every C0/C1 control, tabs and newlines included.
# A newline in a Subject is line injection even without an escape sequence.
_CONTROL_INLINE = re.compile(r"[\x00-\x1f\x7f-\x9f]")

# The body is legitimately multi-line, so tab (\x09) and newline (\x0a) survive.
# Carriage return does not — it is the line-rewrite primitive.
_CONTROL_BLOCK = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def _safe(value: object, pattern: re.Pattern[str] = _CONTROL_INLINE) -> str:
    """Render a value as text with control characters escaped.

    Args:
        value: The value to make terminal-safe
        pattern: Which control-character class to escape

    Returns:
        The value as a string, with control characters shown as \\xNN
    """
    return pattern.sub(lambda m: f"\\x{ord(m.group()):02x}", str(value))


def print_basic_info(msg: Message) -> None:
    """Print basic information about an email.

    Args:
        msg: The parsed message to render

    Raises:
        ValueError: If the message cannot be rendered
    """
    print("\n--- Email Information ---")
    try:
        print(f'{"Sent:":<{_LABEL_WIDTH}} {_safe(msg.date)}')
        print(f'{"Sender:":<{_LABEL_WIDTH}} {_safe(msg.sender)}')

        recipients_str = (
            ", ".join(_safe(r) for r in msg.recipients) if msg.recipients else "None"
        )
        print(f'{"Recipients:":<{_LABEL_WIDTH}} {recipients_str}')

        print(f'{"Subject:":<{_LABEL_WIDTH}} {_safe(msg.subject)}')

        # Truncate first so the preview boundary is measured against the real
        # body, then escape -- escaping expands length and would otherwise move
        # the cut point around depending on what the attacker embedded.
        body_preview = (
            msg.body[:_BODY_PREVIEW_CHARS] + "..."
            if msg.body and len(msg.body) > _BODY_PREVIEW_CHARS
            else msg.body or "None"
        )
        print(
            f'{"Body (excerpt):":<{_LABEL_WIDTH}} {_safe(body_preview, _CONTROL_BLOCK)}'
        )

    except Exception as e:
        raise ValueError(f"Error retrieving email information: {e}") from e


def print_links(msg: Message) -> None:
    """Print links contained within an email.

    Args:
        msg: The parsed message to render
    """
    print("\n--- Links ---")
    if msg.links:
        for idx, link in enumerate(msg.links, start=1):
            print(f"Link {idx}: {_safe(link)}")
    else:
        print("No links found.")


def print_attachments(msg: Message) -> None:
    """Print attachment names for an email.

    Args:
        msg: The parsed message to render
    """
    print("\n--- Attachments ---")
    if msg.attachments:
        for attachment in msg.attachments:
            print(f'{"Attachment:":<{_LABEL_WIDTH}} {_safe(attachment)}')
    else:
        print("No attachments found.")


def print_all(msg: Message) -> None:
    """Render every section of a message.

    Args:
        msg: The parsed message to render
    """
    print_basic_info(msg)
    print_links(msg)
    print_attachments(msg)
