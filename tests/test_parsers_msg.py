"""Field-mapping tests for the .msg parser.

No .msg fixture exists in this repo, so these mock the `extract_msg` boundary
(a third-party library) rather than the code under test. That is a real
confidence limitation: it verifies our mapping from an extract_msg-shaped object
to a Message, but not that extract_msg produces that shape for a genuine Outlook
file. A checked-in anonymized .msg fixture would close the remainder.

Before these existed, parse_msg's entire happy path was unexercised — only its
failure branch was covered.
"""

from datetime import datetime, timezone
from email.message import Message as EmailMessage
from unittest.mock import patch

import pytest

from msgparse import parse_file
from msgparse.parsers.msg import parse_msg


def build_headers(pairs):
    """Build an email.message.Message, which is what extract_msg exposes.

    Assignment appends rather than replaces, so duplicate names survive — which
    is the property the Received chain depends on.
    """
    headers = EmailMessage()
    for key, value in pairs:
        headers[key] = value
    return headers


class FakeRecipient:
    def __init__(self, name, email):
        self.name = name
        self.email = email


class FakeAttachment:
    def __init__(self, long_filename, short_filename):
        self.longFilename = long_filename
        self.shortFilename = short_filename


class FakeMsg:
    """Shaped like the attributes parse_msg reads off extract_msg.Message."""

    def __init__(self, **overrides):
        self.header = build_headers(
            [
                ("Received", "from mail.example.com"),
                ("From", "attacker@example.com"),
                ("Subject", "Invoice overdue"),
            ]
        )
        self.receivedTime = datetime(2025, 1, 15, 10, 30, tzinfo=timezone.utc)
        self.sender = "Attacker <attacker@example.com>"
        self.subject = "Invoice overdue"
        self.body = "Please pay at https://phish.example.com/pay now."
        self.recipients = [FakeRecipient("Jane Smith", "jane@example.com")]
        self.attachments = [FakeAttachment("invoice_final.pdf", "INVOIC~1.PDF")]
        for key, value in overrides.items():
            setattr(self, key, value)


def parse_fake(fake):
    """Run parse_msg against a FakeMsg, bypassing extract_msg's file reading."""
    with patch("msgparse.parsers.msg.extract_msg.Message", return_value=fake):
        return parse_msg("irrelevant.msg")


class TestFieldMapping:
    def test_scalar_fields_map_to_the_right_slots(self):
        msg = parse_fake(FakeMsg())

        assert msg.sender == "Attacker <attacker@example.com>"
        assert msg.subject == "Invoice overdue"
        assert msg.body == "Please pay at https://phish.example.com/pay now."

    def test_headers_flatten_to_colon_separated_lines(self):
        msg = parse_fake(FakeMsg())

        assert "Received: from mail.example.com" in msg.header
        assert "From: attacker@example.com" in msg.header
        assert msg.header.count("\n") == 2


class TestDuplicateHeadersSurvive:
    """Regression guard for the dict() collapse.

    This parser used to build its header block with `dict(msg.header)`. Because
    email.message.Message goes through keys()/__getitem__, dict() keeps only the
    FIRST occurrence of each name — silently discarding every Received hop but
    one, and hiding duplicate From headers. Both are precisely what header
    triage looks for, and Phase 2's analyzer consumes this same string.
    """

    def test_every_received_hop_is_retained(self):
        fake = FakeMsg(
            header=build_headers(
                [
                    ("Received", "from mx.corp.test"),
                    ("Received", "from relay.evil.test (203.0.113.9)"),
                    ("Received", "from origin.evil.test (198.51.100.7)"),
                    ("Subject", "Invoice overdue"),
                ]
            )
        )
        msg = parse_fake(fake)

        assert msg.header.count("Received:") == 3
        assert "203.0.113.9" in msg.header
        assert "198.51.100.7" in msg.header

    def test_duplicate_from_headers_are_retained(self):
        """Conflicting From headers are a live phishing technique."""
        fake = FakeMsg(
            header=build_headers(
                [
                    ("From", "hr@trusted-corp.test"),
                    ("From", "attacker@evil.test"),
                ]
            )
        )
        msg = parse_fake(fake)

        assert "hr@trusted-corp.test" in msg.header
        assert "attacker@evil.test" in msg.header
        assert msg.header.count("From:") == 2

    def test_msg_and_eml_header_blocks_stay_symmetric(self, tmp_path):
        """Identical headers must flatten identically through both parsers."""
        pairs = [
            ("Received", "from mx.corp.test"),
            ("Received", "from relay.evil.test"),
            ("From", "hr@trusted-corp.test"),
            ("Subject", "Invoice overdue"),
        ]

        eml = tmp_path / "sample.eml"
        raw = "".join(f"{k}: {v}\r\n" for k, v in pairs) + "\r\nbody\r\n"
        eml.write_bytes(raw.encode())

        from_eml = parse_file(str(eml)).header
        from_msg = parse_fake(FakeMsg(header=build_headers(pairs))).header

        assert from_eml == from_msg

    def test_received_time_becomes_iso8601(self):
        msg = parse_fake(FakeMsg())

        assert msg.date == "2025-01-15T10:30:00+00:00"

    def test_missing_received_time_yields_none_not_a_crash(self):
        msg = parse_fake(FakeMsg(receivedTime=None))

        assert msg.date is None

    def test_recipients_render_as_name_angle_email(self):
        msg = parse_fake(FakeMsg())

        assert msg.recipients == ["Jane Smith <jane@example.com>"]

    def test_no_recipients_yields_empty_list(self):
        msg = parse_fake(FakeMsg(recipients=[]))

        assert msg.recipients == []

    def test_links_are_extracted_from_the_body(self):
        msg = parse_fake(FakeMsg())

        assert msg.links == ["https://phish.example.com/pay"]

    def test_empty_body_yields_no_links(self):
        msg = parse_fake(FakeMsg(body=""))

        assert msg.links == []


class TestAttachmentNameFallback:
    def test_long_filename_preferred(self):
        msg = parse_fake(FakeMsg())

        assert msg.attachments == ["invoice_final.pdf"]

    def test_falls_back_to_short_filename(self):
        fake = FakeMsg(attachments=[FakeAttachment(None, "INVOIC~1.PDF")])
        msg = parse_fake(fake)

        assert msg.attachments == ["INVOIC~1.PDF"]

    def test_attachment_names_are_never_used_as_paths(self):
        """Traversal-looking names are collected verbatim, never resolved.

        parse_msg only records names; nothing in this package writes attachment
        bytes to disk. This pins that property so a future 'save attachments'
        feature has to consciously break it.
        """
        fake = FakeMsg(attachments=[FakeAttachment("../../../etc/passwd", None)])
        msg = parse_fake(fake)

        assert msg.attachments == ["../../../etc/passwd"]


class TestFailurePath:
    def test_parse_failure_is_wrapped_in_valueerror(self):
        with patch(
            "msgparse.parsers.msg.extract_msg.Message",
            side_effect=OSError("not an OLE container"),
        ):
            with pytest.raises(ValueError, match="Failed to parse MSG file"):
                parse_msg("corrupt.msg")


class TestDispatch:
    def test_msg_extension_routes_to_the_msg_parser(self, tmp_path):
        """Covers the .msg branch of parse_file, previously never executed."""
        stub = tmp_path / "sample.MSG"
        stub.write_bytes(b"not really an ole file")

        with patch("msgparse.parsers.msg.extract_msg.Message", return_value=FakeMsg()):
            msg = parse_file(str(stub))

        assert msg.subject == "Invoice overdue"


if __name__ == "__main__":
    pytest.main([__file__])
