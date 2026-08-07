"""Tests for the CLI entrypoint, with emphasis on the egress gate.

`if not args.no_mha and prompt_launch_site(): send_to_mha(msg.header)` is the
control that decides whether message headers leave the machine. It lives in
cli.py rather than egress.py, so it needs testing here.

Egress is mocked at the `webbrowser`/`pyperclip` boundary inside `msgparse.egress`
rather than by mocking `send_to_mha` itself — that way a future code path that
calls `send_to_mha` directly, bypassing the gate, still trips these tests.
"""

import subprocess  # nosec B404 - fixed argv, no shell, no untrusted input (see below)
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from msgparse import parse_file
from msgparse.cli import main
from msgparse.egress import MHA_SITE_URL

SAMPLE = str(Path(__file__).parent / "sample_email.eml")


def run_cli(monkeypatch, argv, answer=None):
    """Invoke main() with mocked egress, returning (exit_code, copy, open).

    Args:
        monkeypatch: pytest monkeypatch fixture
        argv: CLI arguments after the program name
        answer: canned response for the MHA prompt, or None to leave input unset

    Returns:
        Tuple of (exit code, pyperclip.copy mock, webbrowser.open mock)
    """
    monkeypatch.setattr(sys, "argv", ["msgparse", *argv])
    if answer is not None:
        monkeypatch.setattr("builtins.input", lambda *_: answer)

    with (
        patch("msgparse.egress.pyperclip.copy") as mock_copy,
        patch("msgparse.egress.webbrowser.open") as mock_open,
    ):
        code = main()

    return code, mock_copy, mock_open


class TestEgressGate:
    """Nothing may leave the machine unless the operator opts in."""

    def test_no_mha_flag_suppresses_egress(self, monkeypatch, capsys):
        code, mock_copy, mock_open = run_cli(monkeypatch, ["--no-mha", SAMPLE])

        assert code == 0
        mock_copy.assert_not_called()
        mock_open.assert_not_called()
        # the parse itself still ran
        assert "Email Information" in capsys.readouterr().out

    def test_declining_the_prompt_suppresses_egress(self, monkeypatch):
        code, mock_copy, mock_open = run_cli(monkeypatch, [SAMPLE], answer="n")

        assert code == 0
        mock_copy.assert_not_called()
        mock_open.assert_not_called()

    def test_accepting_the_prompt_sends_exactly_the_headers(self, monkeypatch):
        expected_headers = parse_file(SAMPLE).header

        code, mock_copy, mock_open = run_cli(monkeypatch, [SAMPLE], answer="y")

        assert code == 0
        mock_copy.assert_called_once_with(expected_headers)
        mock_open.assert_called_once_with(MHA_SITE_URL)

    def test_no_mha_wins_even_if_input_would_say_yes(self, monkeypatch):
        """The flag short-circuits before the prompt is ever shown."""
        code, mock_copy, mock_open = run_cli(
            monkeypatch, ["--no-mha", SAMPLE], answer="y"
        )

        assert code == 0
        mock_copy.assert_not_called()
        mock_open.assert_not_called()


class TestMainExitCodes:
    """main() returns a process exit code rather than raising."""

    def test_missing_file_returns_one(self, monkeypatch, capsys):
        code, _, _ = run_cli(monkeypatch, ["--no-mha", "/nope/does-not-exist.eml"])

        assert code == 1
        assert "File not found" in capsys.readouterr().out

    def test_keyboard_interrupt_at_prompt_returns_zero(self, monkeypatch):
        def _interrupt(*_):
            raise KeyboardInterrupt()

        monkeypatch.setattr(sys, "argv", ["msgparse"])
        monkeypatch.setattr("builtins.input", _interrupt)

        assert main() == 0

    def test_unexpected_error_returns_one(self, monkeypatch, capsys):
        monkeypatch.setattr(sys, "argv", ["msgparse", "--no-mha", SAMPLE])

        with patch(
            "msgparse.model.Message.from_file", side_effect=RuntimeError("boom")
        ):
            code = main()

        assert code == 1
        assert "boom" in capsys.readouterr().out

    def test_clipboard_failure_is_caught_not_crashed(self, monkeypatch, capsys):
        """pyperclip raises on headless hosts with no xclip/xsel installed."""
        monkeypatch.setattr(sys, "argv", ["msgparse", SAMPLE])
        monkeypatch.setattr("builtins.input", lambda *_: "y")

        with (
            patch(
                "msgparse.egress.pyperclip.copy",
                side_effect=RuntimeError("no clipboard mechanism"),
            ),
            patch("msgparse.egress.webbrowser.open"),
        ):
            code = main()

        assert code == 1
        assert "no clipboard mechanism" in capsys.readouterr().out


class TestPackagingEntrypoint:
    """pyproject pointed the console script at a module that could not import."""

    def test_module_entrypoint_reports_version(self):
        # nosec B603 - argv is a fixed literal list built from sys.executable,
        # shell=False (the default), and no element derives from user or file
        # input. A subprocess is the point: importing cli.main() in-process
        # would not catch a broken `python -m msgparse` wiring.
        result = subprocess.run(  # nosec B603
            [sys.executable, "-m", "msgparse", "--version"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

        assert result.returncode == 0, result.stderr
        assert "msgparse" in result.stdout

    def test_console_script_is_registered(self):
        from importlib.metadata import entry_points

        scripts = entry_points(group="console_scripts")
        msgparse_script = [e for e in scripts if e.name == "msgparse"]

        assert msgparse_script, "console_scripts entry point 'msgparse' not registered"
        assert msgparse_script[0].value == "msgparse.cli:main"


if __name__ == "__main__":
    pytest.main([__file__])
