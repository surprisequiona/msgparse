# msgparse

A Python utility for parsing and analyzing email files in MSG and EML formats. Extract email metadata, headers, attachments, and links with ease.

## Features

- **Multi-format support**: Parse both `.msg` (Outlook) and `.eml` (standard email) files
- **Comprehensive parsing**: Extract headers, sender, recipients, subject, body, attachments, and embedded links
- **Header analysis**: Copy email headers to clipboard for analysis with Microsoft Message Header Analyzer (MHA). This egress path is isolated in `msgparse.egress`, the only module that sends data off the machine; a local (no-egress) header analyzer is planned to replace it
- **Command-line interface**: Easy-to-use CLI for quick email analysis
- **Structured output**: Clean, formatted display of email information

## Installation

### Option 1: Using pip (Recommended)

```bash
git clone https://github.com/surprisequiona/msgparse.git
cd msgparse
pip install .
```

`pyproject.toml` declares `poetry-core` as the build backend, but pip fetches
that automatically via PEP 517 — Poetry itself is not required to install or
develop this project.

### Option 2: Using Poetry

```bash
git clone https://github.com/surprisequiona/msgparse.git
cd msgparse
poetry install
```

Note that `poetry.lock` has drifted from the versions currently installed in
development, so the two paths do not resolve identical dependency trees today.

### Prerequisites

- Python 3.11+

## Usage

### Command Line

```bash
# After installation
msgparse email.msg
msgparse /path/to/email.eml

# Equivalently, via the module
python -m msgparse email.msg

# Show help
msgparse --help

# Skip the MHA prompt (no data leaves the machine)
msgparse --no-mha email.msg

# Interactive mode (no file specified)
msgparse

# If you installed with Poetry
poetry run msgparse email.msg
```

### Programmatic Usage

```python
from msgparse import Message, render

# Load from file (auto-detects format)
msg = Message.from_file('email.msg')

# Print all information
render.print_all(msg)

# Access individual components
print(f"Subject: {msg.subject}")
print(f"Sender: {msg.sender}")
print(f"Recipients: {msg.recipients}")
print(f"Attachments: {msg.attachments}")
print(f"Links: {msg.links}")
```

`msgparse.parse_file()` is also available directly if you don't need the `Message`
classmethod form. `Message` itself is data-only — `print_basic_info`, `print_links`,
`print_attachments`, and `print_all` are functions in `msgparse.render`, not methods
on `Message`.

## Output Example

```
--- Email Information ---
Sent:           2025-01-15T10:30:00+00:00
Sender:         John Doe <john@example.com>
Recipients:     Jane Smith <jane@example.com>
Subject:        Important Meeting Update
Body (excerpt): Please note the meeting has been rescheduled to...

--- Links ---
Link 1: https://example.com/meeting-details
Link 2: https://calendar.example.com/event/123

--- Attachments ---
Attachment:     meeting-agenda.pdf
Attachment:     updated-schedule.xlsx
```

## Features in Detail

### Message Header Analysis
- Automatically copies email headers to clipboard
- Option to launch Microsoft Message Header Analyzer (MHA) for detailed header analysis
- Useful for troubleshooting email delivery issues and analyzing email routing

### Supported File Formats
- **MSG files**: Microsoft Outlook message files
- **EML files**: Standard RFC 822 email message files

### Data Extraction
- **Headers**: Full email headers for technical analysis
- **Metadata**: Date, sender, recipients, subject
- **Content**: Email body text
- **Attachments**: List of attached files with names
- **Links**: Automatically extracted URLs from email body

## Development

The dev loop for this repo uses the stdlib `venv` + `pip` — Poetry is **not**
required for development, even though `pyproject.toml` still declares Poetry as
the packaging backend.

### Setting up Development Environment

```bash
git clone https://github.com/surprisequiona/msgparse.git
cd msgparse
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
pip install pytest pytest-cov pre-commit
pre-commit install
```

`pre-commit` hooks (formatting, linting, secret scanning, bandit) must be
installed and passing before any commit — see `.pre-commit-config.yaml`.

### Running Tests

```bash
./.venv/bin/python -m pytest
```

93 tests currently pass.

### Building and Publishing

```bash
# Build the package
poetry build

# Install from local dist
pip install dist/msgparse-1.0.0-py3-none-any.whl

# Publish to PyPI (requires authentication)
poetry publish
```

## Dependencies

- `extract-msg`: For parsing MSG files
- `pyperclip`: For clipboard operations
- `email` (built-in): For parsing EML files
- `re` (built-in): For link extraction

### Development Dependencies
- `pytest`: Testing framework
- `pytest-cov`: Coverage reporting

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Add tests for new functionality
5. Run tests (`poetry run pytest`)
6. Commit your changes (`git commit -m 'Add amazing feature'`)
7. Push to the branch (`git push origin feature/amazing-feature`)
8. Open a Pull Request

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
