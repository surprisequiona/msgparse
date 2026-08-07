"""Format-specific loaders that turn a file on disk into a `Message`."""

from msgparse.parsers.dispatch import SUPPORTED_EXTENSIONS, parse_file
from msgparse.parsers.eml import parse_eml
from msgparse.parsers.msg import parse_msg

__all__ = ["SUPPORTED_EXTENSIONS", "parse_eml", "parse_file", "parse_msg"]
