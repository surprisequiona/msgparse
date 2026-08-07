"""The Message data model.

Data only. This module performs no I/O and knows nothing about how a message is
displayed — that is the job of `msgparse.render`. Keeping presentation out of the
model is what allows a second frontend (the localhost web UI) to consume the same
parse result without dragging terminal formatting along with it.

The `from_*` classmethods are thin constructor facades over `msgparse.parsers`.
They import inside the method body on purpose: the parsers return a `Message`, so
a module-level import here would be circular.
"""

from dataclasses import dataclass


@dataclass
class Message:
    """Common attributes for a parsed email message."""

    header: str | None = None
    date: str | None = None
    sender: str | None = None
    recipients: list[str] | None = None
    subject: str | None = None
    body: str | None = None
    attachments: list[str] | None = None
    links: list[str] | None = None

    @classmethod
    def from_msg(cls, file: str) -> "Message":
        """Load a .msg file and extract message data.

        Args:
            file: Path to the .msg file

        Returns:
            Message object with extracted data

        Raises:
            ValueError: If file cannot be parsed as MSG format
        """
        from msgparse.parsers.msg import parse_msg

        return parse_msg(file)

    @classmethod
    def from_eml(cls, file: str) -> "Message":
        """Load a .eml file and extract message data.

        Args:
            file: Path to the .eml file

        Returns:
            Message object with extracted data

        Raises:
            ValueError: If file cannot be parsed as EML format
            FileNotFoundError: If file does not exist
        """
        from msgparse.parsers.eml import parse_eml

        return parse_eml(file)

    @classmethod
    def from_file(cls, file: str) -> "Message":
        """Load an email from file, auto-detecting format.

        Args:
            file: Path to the email file (.msg or .eml)

        Returns:
            Message object with extracted data

        Raises:
            ValueError: If file format is not supported
            FileNotFoundError: If file does not exist
        """
        from msgparse.parsers.dispatch import parse_file

        return parse_file(file)
