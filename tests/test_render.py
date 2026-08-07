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
