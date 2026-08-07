"""Command-line entrypoint."""

import argparse
import os
import sys

from msgparse import __version__, render
from msgparse.egress import prompt_launch_site, send_to_mha
from msgparse.model import Message


def build_parser() -> argparse.ArgumentParser:
    """Construct the argument parser.

    Returns:
        The configured ArgumentParser
    """
    parser = argparse.ArgumentParser(
        prog="msgparse",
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
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    return parser


def main() -> int:
    """Main entrypoint.

    Returns:
        Process exit code
    """
    args = build_parser().parse_args()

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
        render.print_all(msg)

        # --- handle MHA integration unless disabled
        if not args.no_mha and prompt_launch_site():
            send_to_mha(msg.header)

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
