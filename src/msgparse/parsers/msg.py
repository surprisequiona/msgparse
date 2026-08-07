"""Loader for .msg (Microsoft Outlook / OLE compound file) messages.

Note for the Phase 3 web frontend: `extract_msg` walks an OLE container, which is
a real parser attack surface when the input is an uploaded sample rather than a
local file. The org-deployment seam runs this behind a subprocess backend with a
timeout and rlimits; the localhost build calls it in-process.
"""

import extract_msg

from msgparse.links import extract_links
from msgparse.model import Message


def parse_msg(file: str) -> Message:
    """Parse a .msg file into a Message.

    Args:
        file: Path to the .msg file

    Returns:
        Message object with extracted data

    Raises:
        ValueError: If file cannot be parsed as MSG format
    """
    try:
        msg = extract_msg.Message(file)
    except Exception as e:
        raise ValueError(f"Failed to parse MSG file '{file}': {e}") from e

    # .items() rather than dict(): msg.header is an email.message.Message, and
    # dict() of one goes through keys()/__getitem__, which returns only the FIRST
    # occurrence of each name. That silently collapses the Received chain to a
    # single hop and hides duplicate From headers -- both of which are exactly
    # what header triage exists to look at. The .eml parser already does this
    # correctly; the two paths must stay symmetric.
    headers_str = "\n".join(f"{k}: {v}" for k, v in msg.header.items())

    # normalize datetime
    dt = msg.receivedTime  # already a datetime object
    date_str = dt.isoformat() if dt else None

    recipients = [f"{r.name} <{r.email}>" for r in msg.recipients]
    attachments = [a.longFilename or a.shortFilename for a in msg.attachments]

    return Message(
        header=headers_str,
        date=date_str,
        sender=msg.sender,
        recipients=recipients,
        subject=msg.subject,
        body=msg.body,
        attachments=attachments,
        links=extract_links(msg.body),
    )
