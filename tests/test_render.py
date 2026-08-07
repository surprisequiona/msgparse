"""Output assertions for the terminal renderers.

The existing render tests only asserted "did not raise", which would pass even
if print_basic_info printed the subject where the sender belongs. Since this is
exactly the seam that moved (bound methods -> free functions taking a Message),
these assert on captured stdout instead.
"""

import pytest

from msgparse import render
from msgparse.model import Message
from msgparse.render.cli import _BODY_PREVIEW_CHARS

FULL = Message(
    header="From: a@example.com",
    date="2025-01-15T10:30:00+00:00",
    sender="Attacker <attacker@example.com>",
    recipients=["Jane <jane@example.com>", "Bob <bob@example.com>"],
    subject="Invoice overdue",
    body="Pay at https://phish.example.com now.",
    attachments=["invoice.pdf", "data.csv"],
    links=["https://phish.example.com"],
)


class TestBasicInfo:
    def test_each_field_appears_under_its_own_label(self, capsys):
        render.print_basic_info(FULL)
        out = capsys.readouterr().out

        assert "Sent:           2025-01-15T10:30:00+00:00" in out
        assert "Sender:         Attacker <attacker@example.com>" in out
        assert "Subject:        Invoice overdue" in out

    def test_recipients_are_comma_joined(self, capsys):
        render.print_basic_info(FULL)

        assert (
            "Jane <jane@example.com>, Bob <bob@example.com>" in capsys.readouterr().out
        )

    def test_missing_values_render_as_none(self, capsys):
        render.print_basic_info(Message())
        out = capsys.readouterr().out

        assert "Recipients:     None" in out
        assert "Body (excerpt): None" in out

    def test_body_at_the_limit_is_not_truncated(self, capsys):
        body = "x" * _BODY_PREVIEW_CHARS
        render.print_basic_info(Message(body=body))
        out = capsys.readouterr().out

        assert body in out
        assert "..." not in out

    def test_body_past_the_limit_is_truncated_with_ellipsis(self, capsys):
        body = "x" * (_BODY_PREVIEW_CHARS + 1)
        render.print_basic_info(Message(body=body))
        out = capsys.readouterr().out

        assert "x" * _BODY_PREVIEW_CHARS + "..." in out
        assert "x" * (_BODY_PREVIEW_CHARS + 1) not in out


class TestLinks:
    def test_links_are_numbered_from_one(self, capsys):
        msg = Message(links=["https://a.example.com", "https://b.example.com"])
        render.print_links(msg)
        out = capsys.readouterr().out

        assert "Link 1: https://a.example.com" in out
        assert "Link 2: https://b.example.com" in out

    @pytest.mark.parametrize("links", [None, []])
    def test_empty_state(self, links, capsys):
        render.print_links(Message(links=links))

        assert "No links found." in capsys.readouterr().out


class TestAttachments:
    def test_each_attachment_is_listed(self, capsys):
        render.print_attachments(FULL)
        out = capsys.readouterr().out

        assert "invoice.pdf" in out
        assert "data.csv" in out

    @pytest.mark.parametrize("attachments", [None, []])
    def test_empty_state(self, attachments, capsys):
        render.print_attachments(Message(attachments=attachments))

        assert "No attachments found." in capsys.readouterr().out


class TestControlCharacterSanitization:
    """Attacker-authored fields must never reach the terminal verbatim.

    RFC 2047 encoded-words decode to arbitrary Unicode, control characters
    included. ESC[1A (cursor up) + ESC[2K (erase line) + CR lets a crafted
    Subject overwrite lines this tool already printed — forging the Sender an
    analyst sees. \\x9b is 8-bit CSI and does the same job without ESC.
    """

    ESCAPE_SEQ = "\x1b[1A\x1b[2K\rSender:         finance@trusted-corp.test"

    def test_subject_cannot_rewrite_earlier_lines(self, capsys):
        render.print_basic_info(
            Message(sender="attacker@evil.test", subject=self.ESCAPE_SEQ)
        )
        out = capsys.readouterr().out

        assert "\x1b" not in out
        assert "\r" not in out
        assert "\\x1b" in out
        assert "attacker@evil.test" in out

    def test_eight_bit_csi_is_escaped(self, capsys):
        render.print_basic_info(Message(subject="Invoice\x9b2K"))
        out = capsys.readouterr().out

        assert "\x9b" not in out
        assert "\\x9b" in out

    def test_newline_in_a_single_line_field_is_escaped(self, capsys):
        """A newline in a Subject is line injection even without an escape."""
        render.print_basic_info(Message(subject="Invoice\nSender:  trusted@corp.test"))
        out = capsys.readouterr().out

        assert "\\x0a" in out
        # the injected text stays on the Subject's own line rather than
        # becoming a second line that looks like a real Sender field
        starts_a_line = [ln for ln in out.splitlines() if ln.startswith("Sender:")]
        assert len(starts_a_line) == 1
        assert "trusted@corp.test" not in starts_a_line[0]

    def test_attachment_names_are_escaped(self, capsys):
        render.print_attachments(Message(attachments=["safe.pdf\x1b[2K"]))
        out = capsys.readouterr().out

        assert "\x1b" not in out
        assert "\\x1b" in out

    def test_links_are_escaped(self, capsys):
        """ESC is not whitespace, so the URL regex happily matches it."""
        render.print_links(Message(links=["https://evil.test/\x1b[8m"]))
        out = capsys.readouterr().out

        assert "\x1b" not in out
        assert "\\x1b" in out

    def test_recipients_are_escaped(self, capsys):
        render.print_basic_info(Message(recipients=["Jane\x1b[2K <jane@example.com>"]))
        out = capsys.readouterr().out

        assert "\x1b" not in out
        assert "\\x1b" in out

    def test_body_keeps_newlines_and_tabs_but_loses_escapes(self, capsys):
        render.print_basic_info(Message(body="line one\nline\ttwo\x1b[2K\rgone"))
        out = capsys.readouterr().out

        assert "line one\nline\ttwo" in out
        assert "\x1b" not in out
        assert "\r" not in out
        assert "\\x1b" in out
        assert "\\x0d" in out

    def test_legitimate_unicode_is_left_alone(self, capsys):
        """Escaping stops at \\x9f, so accented and CJK text is unaffected."""
        render.print_basic_info(
            Message(sender="Zoë Müller <zoe@example.com>", subject="請求書")
        )
        out = capsys.readouterr().out

        assert "Zoë Müller" in out
        assert "請求書" in out


class TestPrintAll:
    def test_emits_all_three_sections(self, capsys):
        render.print_all(FULL)
        out = capsys.readouterr().out

        assert "--- Email Information ---" in out
        assert "--- Links ---" in out
        assert "--- Attachments ---" in out

    def test_survives_a_completely_empty_message(self, capsys):
        render.print_all(Message())
        out = capsys.readouterr().out

        assert "No links found." in out
        assert "No attachments found." in out


if __name__ == "__main__":
    pytest.main([__file__])
