"""Loader for .eml (RFC 822 / RFC 5322) messages."""

from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime

from msgparse.links import extract_links
from msgparse.model import Message


def parse_eml(file: str) -> Message:
    """Parse a .eml file into a Message.

    Args:
        file: Path to the .eml file

    Returns:
        Message object with extracted data

    Raises:
        ValueError: If file cannot be parsed as EML format
        FileNotFoundError: If file does not exist
    """
    try:
        with open(file, "rb") as f:
            eml = BytesParser(policy=policy.default).parse(f)
    except FileNotFoundError as e:
        raise FileNotFoundError(f"EML file not found: '{file}'") from e
    except Exception as e:
        raise ValueError(f"Failed to parse EML file '{file}': {e}") from e

    # --- normalize headers
    headers_str = "\n".join(f"{k}: {v}" for k, v in eml.items())

    # --- normalize datetime
    date_raw = eml.get("Date")
    dt = parsedate_to_datetime(date_raw) if date_raw else None
    date_str = dt.isoformat() if dt else None

    # --- extract recipients
    recipients = eml.get_all("To", []) or []

    # --- extract body
    body = None
    attachments = []
    if eml.is_multipart():
        for part in eml.walk():
            cd = part.get_content_disposition()
            if cd == "attachment":
                attachments.append(part.get_filename())
            elif part.get_content_type() == "text/plain" and not body:
                body = part.get_content()
    else:
        body = eml.get_content()

    return Message(
        header=headers_str,
        date=date_str,
        sender=eml.get("From"),
        recipients=recipients,
        subject=eml.get("Subject"),
        body=body,
        attachments=attachments,
        links=extract_links(body or ""),
    )
