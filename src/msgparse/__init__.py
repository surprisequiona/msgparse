"""msgparse - Email Message Parser

A Python utility for parsing and analyzing email files in MSG and EML formats.
Extracts email metadata, headers, attachments, and links.

Supported formats:
    - .msg (Microsoft Outlook message files)
    - .eml (Standard RFC 822 email message files)

Usage:
    python -m msgparse email.msg
    python -m msgparse /path/to/email.eml
    msgparse --help
"""

from msgparse import render
from msgparse.links import extract_links
from msgparse.model import Message
from msgparse.parsers import parse_eml, parse_file, parse_msg

__version__ = "1.0.0"

__all__ = [
    "Message",
    "__version__",
    "extract_links",
    "parse_eml",
    "parse_file",
    "parse_msg",
    "render",
]
