# CLAUDE.md — msgparse

## What this is

A CLI (and importable library) that parses `.msg` and `.eml` email files for
phishing/header triage: sender, recipients, subject, body, attachments, extracted
links, and raw headers.

## Package layout — what each module owns

```
src/msgparse/
  __init__.py          # public API re-exports: Message, parse_file, parse_msg,
                        # parse_eml, extract_links, render
  model.py              # Message dataclass. Data only.
  links.py              # extract_links() — URL extraction from body text. No I/O,
                         # no rendering policy (defanging/escaping is the caller's job).
  parsers/
    __init__.py
    msg.py               # .msg (OLE/extract_msg) -> Message
    eml.py               # .eml (email.policy.default) -> Message
    dispatch.py          # parse_file(): extension-based format detection
  render/
    __init__.py
    cli.py                # terminal renderers: print_basic_info, print_links,
                           # print_attachments, print_all — each takes a Message
  egress.py              # the only module that sends data off the machine
  cli.py                 # argparse entrypoint, wires parse -> render -> egress
  __main__.py             # `python -m msgparse`
```

## Hard constraints (do not violate when editing)

- **`msgparse.model` never imports I/O or rendering.** `Message` is a plain
  dataclass with `from_msg`/`from_eml`/`from_file` classmethods that call into
  `msgparse.parsers` (import is inside the method body to avoid a circular
  import — parsers construct `Message`, `model` must not import parsers at
  module scope). No `print`, no `open()`, no network calls belong here. This is
  what lets a second frontend (a planned localhost web UI) consume the same
  parse result without dragging terminal formatting along.
- **`msgparse.egress` is the only module that sends data off the machine.**
  Currently one function, `send_to_mha()`, which copies headers to the
  clipboard and opens `https://mha.azurewebsites.net/` in a browser — an
  explicit, CLI-gated opt-in (`prompt_launch_site()`), never automatic. Any new
  code path that talks to the network, a remote clipboard sync target, or an
  external service belongs here, not scattered elsewhere, so it stays a single
  point where egress can be audited or gated.
- **Two unconditional render rules, not configurable, not a toggle:**
  1. `render/cli.py` sanitizes control characters before anything reaches the
     terminal (`_safe()` in that module). Attacker-authored fields (subject,
     sender, filenames, body) can carry ANSI/C0/C1 control sequences via RFC
     2047 decoded Unicode; unsanitized output is a line-injection / spoofing
     vector against the analyst reading it.
  2. The planned web frontend must defang every URL before display and must
     never render an email body as HTML. Both rules apply to *every* build
     (localhost and any future org deployment) — a config flag that
     re-enables raw rendering is explicitly rejected as a footgun.

## Dev workflow

- Stdlib `venv` + `pip`, not Poetry, even though `pyproject.toml` still
  declares the Poetry build backend for packaging metadata.
- `pre-commit install` must be run and `pre-commit run --all-files` must pass
  before any commit (hooks: trailing-whitespace/EOF/yaml/toml/json checks,
  gitleaks, detect-secrets, bandit, ruff + ruff-format — see
  `.pre-commit-config.yaml`).
- Tests: `./.venv/bin/python -m pytest` (93 passing as of this writing).

## Current state

Phase 0 (repo hygiene) and Phase 1 (package restructure, formerly a single
`src/msgparse.py` file) have shipped. Phases 2 (local header analyzer), 3
(localhost web UI), and 4 (`msgparse serve` / Docker) are planned but not
built — see `docs/plan-local-analyzer.md` for the full plan, locked decisions,
and the carried-forward security review findings. Don't treat that plan
document's Phase 2–4 content as shipped behavior.
