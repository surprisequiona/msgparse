"""Tests for the one module that sends data off the machine.

These exist because `egress.py` is the package's only data-exfiltration path and
it previously had no tests at all. The shell-invocation guard below is a direct
regression guard for the os.system -> webbrowser.open fix.
"""

from unittest.mock import patch

import pytest

from msgparse.egress import MHA_SITE_URL, prompt_launch_site, send_to_mha

HEADERS = "Received: from mail.internal.example.com\nTo: analyst@example.com"


class TestSendToMha:
    """send_to_mha is the actual egress call."""

    def test_copies_headers_and_opens_site(self):
        with (
            patch("msgparse.egress.pyperclip.copy") as mock_copy,
            patch("msgparse.egress.webbrowser.open") as mock_open,
        ):
            send_to_mha(HEADERS)

        mock_copy.assert_called_once_with(HEADERS)
        mock_open.assert_called_once_with(MHA_SITE_URL)

    def test_none_headers_copy_empty_string_not_the_word_none(self):
        """`None` must not reach the clipboard as the literal string "None"."""
        with (
            patch("msgparse.egress.pyperclip.copy") as mock_copy,
            patch("msgparse.egress.webbrowser.open"),
        ):
            send_to_mha(None)

        mock_copy.assert_called_once_with("")

    def test_does_not_invoke_a_shell(self):
        """Regression guard: this call used to be os.system(f"open {url}").

        That tripped bandit B605 (CWE-78) and was macOS-only. If anyone
        reintroduces a shell invocation here, this fails.
        """
        with (
            patch("msgparse.egress.pyperclip.copy"),
            patch("msgparse.egress.webbrowser.open"),
            patch("os.system") as mock_system,
            patch("os.popen") as mock_popen,
            patch("subprocess.run") as mock_run,
            patch("subprocess.Popen") as mock_subproc,
            patch("subprocess.call") as mock_call,
        ):
            send_to_mha(HEADERS)

        mock_system.assert_not_called()
        mock_popen.assert_not_called()
        mock_run.assert_not_called()
        mock_subproc.assert_not_called()
        mock_call.assert_not_called()

    def test_target_is_the_expected_host(self):
        """Pin the egress destination so a redirect elsewhere is a visible diff."""
        assert MHA_SITE_URL == "https://mha.azurewebsites.net/"


class TestPromptLaunchSite:
    """The opt-in prompt. Anything other than an explicit yes must be False."""

    @pytest.mark.parametrize("answer", ["y", "Y", "yes", "YES", "  yes  "])
    def test_affirmative_answers(self, answer, monkeypatch):
        monkeypatch.setattr("builtins.input", lambda *_: answer)
        assert prompt_launch_site() is True

    @pytest.mark.parametrize("answer", ["n", "no", "", "   ", "maybe", "ye", "yy"])
    def test_everything_else_declines(self, answer, monkeypatch):
        monkeypatch.setattr("builtins.input", lambda *_: answer)
        assert prompt_launch_site() is False

    @pytest.mark.parametrize("boom", [EOFError, KeyboardInterrupt])
    def test_interrupted_input_declines(self, boom, monkeypatch):
        def _raise(*_):
            raise boom()

        monkeypatch.setattr("builtins.input", _raise)
        assert prompt_launch_site() is False
