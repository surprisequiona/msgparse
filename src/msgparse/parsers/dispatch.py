"""Format detection and dispatch to the right loader."""

import os

from msgparse.model import Message
from msgparse.parsers.eml import parse_eml
from msgparse.parsers.msg import parse_msg

SUPPORTED_EXTENSIONS = (".msg", ".eml")


def parse_file(file: str) -> Message:
    """Parse an email file, auto-detecting format from its extension.

    Args:
        file: Path to the email file (.msg or .eml)

    Returns:
        Message object with extracted data

    Raises:
        ValueError: If file format is not supported
        FileNotFoundError: If file does not exist
    """
    if not os.path.exists(file):
        raise FileNotFoundError(f"File not found: '{file}'")

    file_lower = str(file).lower()
    if file_lower.endswith(".eml"):
        return parse_eml(file)
    elif file_lower.endswith(".msg"):
        return parse_msg(file)
    else:
        raise ValueError(
            f"Unsupported file format: {file}. Supported formats: .msg, .eml"
        )
