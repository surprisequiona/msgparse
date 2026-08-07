"""msgparse - Email Message Parser

A Python utility for parsing and analyzing email files in MSG and EML formats.
Extracts email metadata, headers, attachments, and links with ease.

Supported formats:
    - .msg (Microsoft Outlook message files)
    - .eml (Standard RFC 822 email message files)

Usage:
    python -m msgparse email.msg
    python -m msgparse /path/to/email.eml
    msgparse --help
"""

import argparse
from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
import os
import re
import sys
import webbrowser
import extract_msg
import pyperclip


MHA_SITE_URL = "https://mha.azurewebsites.net/"


def extract_links(text: str) -> list[str]:
    """Extract http/https urls from text.

    Args:
        text: The text to search for URLs

    Returns:
        List of URLs found in the text
    """
    if not text:
        return []
    # Case-insensitive regex to catch both HTTP and HTTPS
    url_pattern = r"(?i)(https?://[^\s]+)"
    matches = re.findall(url_pattern, text)

    # Clean up URLs by removing trailing punctuation
    cleaned_matches = []
    for match in matches:
        # Remove trailing punctuation (., ), !, ?, ;, :)
        cleaned = re.sub(r'[.,):;"!?\s]+$', "", match)
        cleaned_matches.append(cleaned)

    return cleaned_matches


def prompt_launch_site() -> bool:
    """Present user opportunity to launch MSFT header analyzer website.

    Returns:
        True if user wants to launch MHA site, False otherwise
    """
    try:
        choice = input("Copy headers & launch MHA site? (y/n): ").lower().strip()
        return choice in ["y", "yes"]
    except (EOFError, KeyboardInterrupt):
        return False


@dataclass
class Message:
    """Dataclass to hold common  attributes for email messages"""

    header: str | None = None
    date: str | None = None
    sender: str | None = None
    recipients: list[str] | None = None
    subject: str | None = None
    body: str | None = None
    attachments: list[str] | None = None
    links: list[str] | None = None

    # --- msg loader
    @classmethod
    def from_msg(cls, file: str) -> "Message":
        """Load .msg files and extract message data.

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

        headers = dict(msg.header)
        headers_str = "\n".join(f"{k}: {v}" for k, v in headers.items())

        # normalize datetime
        dt = msg.receivedTime  # already a datetime object
        date_str = dt.isoformat() if dt else None

        recipients = [f"{r.name} <{r.email}>" for r in msg.recipients]
        attachments = [a.longFilename or a.shortFilename for a in msg.attachments]

        return cls(
            header=headers_str,
            date=date_str,
            sender=msg.sender,
            recipients=recipients,
            subject=msg.subject,
            body=msg.body,
            attachments=attachments,
            links=extract_links(msg.body),
        )

    # --- eml loader
    @classmethod
    def from_eml(cls, file: str) -> "Message":
        """Load .eml files and extract message data.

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

        return cls(
            header=headers_str,
            date=date_str,
            sender=eml.get("From"),
            recipients=recipients,
            subject=eml.get("Subject"),
            body=body,
            attachments=attachments,
            links=extract_links(body or ""),
        )

    # --- dispatcher
    @classmethod
    def from_file(cls, file: str) -> "Message":
        """Load email from file, auto-detecting format.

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
            return cls.from_eml(file)
        elif file_lower.endswith(".msg"):
            return cls.from_msg(file)
        else:
            raise ValueError(
                f"Unsupported file format: {file}. Supported formats: .msg, .eml"
            )

    # --- output shortcuts
    def print_basic_info(self):
        """Print basic information about email"""
        print("\n--- Email Information ---")
        try:
            # Print the main email details with formatted alignment
            print(f'{"Sent:":<15} {self.date}')
            print(f'{"Sender:":<15} {self.sender}')

            # Handle None recipients
            recipients_str = ", ".join(self.recipients) if self.recipients else "None"
            print(f'{"Recipients:":<15} {recipients_str}')

            print(f'{"Subject:":<15} {self.subject}')

            # Handle None body
            body_preview = (
                self.body[:200] + "..."
                if self.body and len(self.body) > 200
                else self.body or "None"
            )
            print(f'{"Body (excerpt):":<15} {body_preview}')

        except Exception as e:
            raise ValueError(f"Error retrieving email information: {e}") from e

    def print_links(self):
        """Print links contained within email"""
        print("\n--- Links ---")
        if self.links:
            for idx, link in enumerate(self.links, start=1):
                print(f"Link {idx}: {link}")
        else:
            print("No links found.")

    def print_attachments(self):
        """Print attachments to email"""
        print("\n--- Attachments ---")
        if self.attachments:
            for attachment in self.attachments:
                print(f'{"Attachment:":<15} {attachment}')
        else:
            print("No attachments found.")

    def print_all(self):
        """Shortcut for all prints"""
        self.print_basic_info()
        self.print_links()
        self.print_attachments()


def main():
    """Main entrypoint"""
    parser = argparse.ArgumentParser(
        description="Parse and analyze email files in MSG and EML formats",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples:
  %(prog)s email.msg
  %(prog)s /path/to/email.eml
  %(prog)s --no-mha email.msg

Supported formats: .msg (Outlook), .eml (standard email)

Features:
  • Extract headers, sender, recipients, subject, body
  • List attachments and embedded links
  • Copy headers to clipboard for MHA analysis""",
    )
    parser.add_argument("file", nargs="?", help="Path to the email file (.msg or .eml)")
    parser.add_argument(
        "--no-mha",
        action="store_true",
        help="Skip the Microsoft Header Analyzer prompt and clipboard copy",
    )
    parser.add_argument("--version", action="version", version="%(prog)s 1.0.0")

    args = parser.parse_args()

    try:
        # --- file path from args or prompt user
        if args.file:
            message_path = args.file
        else:
            message_path = input("Enter path to email file: ")

        # --- validate file exists
        if not os.path.exists(message_path):
            print(f"Error: File not found: {message_path}")
            return 1

        # --- parse the message
        msg = Message.from_file(message_path)

        # --- display all information
        msg.print_all()

        # --- handle MHA integration unless disabled
        if not args.no_mha and prompt_launch_site():
            pyperclip.copy(msg.header)
            webbrowser.open(MHA_SITE_URL)

        # --- return success
        return 0

    except KeyboardInterrupt:
        print("\n\nKeyboard interrupt.  Exiting...")
        return 0

    except Exception as e:  # pylint: disable=broad-except
        print(f"Script experienced an error: {e}")
        # --- return failure
        return 1


if __name__ == "__main__":
    sys.exit(main())
