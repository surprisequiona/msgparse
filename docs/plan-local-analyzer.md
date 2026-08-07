# Plan — local header analyzer + localhost web UI

Status: **Phase 0 + Phase 1 in progress.** Phases 2–4 are scoped here for continuity
but are not part of this PR.

## Why

`msgparse` currently ships email headers to `https://mha.azurewebsites.net/` for
analysis (`src/msgparse.py:300-302`). For phishing triage that is data egress —
internal hostnames, routing topology, recipient addresses, internal IPs — to a
third-party endpoint. The goal is a local analyzer that makes that round trip
unnecessary, plus a browser UI so the tool is usable by people who don't live in a
terminal.

## Locked decisions

1. **Localhost-only build**, architected with seams so an org-internal deployment is
   an implementation swap plus config, not a rebuild. See "Seams" below.
2. **MHA escape hatch stays**, but inverted: opt-in on the CLI, config-gated on the
   web surface, never the default. Lands in Phase 2, not Phase 1 — see "Deferred".
3. **Packaging tool unchanged** (Poetry metadata, stdlib venv + pip for the dev loop).
   Poetry is not installed on the dev machine and installing it is a system-path
   change. Migration to PEP 621 `[project]` is a deferred operator decision.

## Seams (built in Phase 3, designed now)

A seam earns its place only if it is cheap now and expensive to retrofit.

| Seam | Localhost impl | Org impl |
|---|---|---|
| Parse isolation | `InProcessBackend` | `SubprocessBackend` (rlimits + timeout) |
| Identity | `LocalPrincipal` via a fixed dependency | OIDC dependency |
| Audit | `NullAuditLog` | real sink |
| Config | `Settings` defaults | env vars, incl. egress kill-switch |
| Result storage | none — parse → render in one request | store + retention policy |
| Limits | generous defaults | tight, same code path |

**Not seams, deliberately:** URL defanging and the no-HTML-body-render rule are
unconditional in every build. A toggle that re-enables rendering attacker HTML is a
footgun. There is also no plugin registry for analyzers — five sub-analyzers called
from one function; a sixth is a 10-line diff either way.

---

## Phase 0 — repo hygiene (this PR)

Prerequisite under the repo-hygiene hard rule: no `.venv`, no pre-commit config, and
`.claude/context.md` is not ignored.

| # | Step | Files | Acceptance |
|---|---|---|---|
| 0.1 | Create `.venv`, install runtime + dev deps | `.venv/` (ignored) | `which python` resolves in-project |
| 0.2 | Add pre-commit config | `.pre-commit-config.yaml` | file exists, hooks pin versions |
| 0.3 | Seed detect-secrets baseline | `.secrets.baseline` | `detect-secrets scan` clean |
| 0.4 | Ignore `.claude/context.md` | `.gitignore` | `git check-ignore` confirms |
| 0.5 | Auto-fix existing formatting | `src/msgparse.py`, `tests/*.py` | `pre-commit run --all-files` passes |
| 0.6 | Replace `os.system` with `webbrowser.open` | `src/msgparse.py` | bandit B605 clears |

Operator approved auto-fixing formatting inside this commit so the Phase 1 diff stays
a pure move.

**Deviation from plan (autonomous, logged):** step 0.6 was originally scoped to Phase
1.4. Bandit flagged `os.system(f"open {MHA_SITE_URL}")` as B605 (start-process-with-a-
shell, High/High, CWE-78) and that is an injection-class finding — blocking under the
coordinate gate, and not suppressible with `#nosec` under the repo-hygiene rule. The
argument is a module constant today, so it is not actually reachable for injection,
but `os.system` is the wrong primitive regardless and the call was macOS-only. Fixed
in Phase 0 rather than deferred, because the hygiene gate has to be green before
Phase 1 can commit at all.

## Phase 1 — package restructure (this PR)

`src/msgparse.py` is one module doing four jobs: format loaders, data model, terminal
presentation (`print_*` bolted onto the dataclass), and CLI. The presentation coupling
is what blocks a second frontend — the model can only talk to a terminal.

Also fixes a live bug: `pyproject.toml` declares `msgparse = "msgparse:main"` but the
package is `src/`, so the installed console script cannot import. README works around
it with `python -m src.msgparse`.

Target layout:

```
src/msgparse/
  __init__.py          # public API re-exports
  model.py             # Message dataclass — data only, no I/O, no print
  links.py             # extract_links
  parsers/
    __init__.py
    msg.py             # .msg loader
    eml.py             # .eml loader
    dispatch.py        # from_file format detection
  render/
    __init__.py
    cli.py             # terminal renderers, consume a Message
  egress.py            # MHA escape hatch, isolated so Phase 2 can gate it
  cli.py               # argparse entrypoint
```

| # | Step | Files | Acceptance |
|---|---|---|---|
| 1.1 | Package skeleton + `model.py` + `links.py` | `src/msgparse/{__init__,model,links}.py` | `Message` imports, no print methods |
| 1.2 | Extract parsers | `src/msgparse/parsers/*` | `.msg`/`.eml` parse to identical `Message` |
| 1.3 | Extract renderers | `src/msgparse/render/cli.py` | renderers take a `Message`, return/print |
| 1.4 | Extract egress + CLI | `src/msgparse/{egress,cli}.py` | `webbrowser.open` replaces `os.system` |
| 1.5 | Fix packaging | `pyproject.toml` | `msgparse --help` works from installed script |
| 1.6 | Update tests to new import paths | `tests/*` | full suite green |

**Slicing note:** 1.1–1.6 share an import graph and are therefore **serialized, not
parallel**. Only Phase 0 is disjoint from application code. No parallel dispatch here.

### Behavior changes in Phase 1

Intentionally minimal — this is a move, not a rewrite:

- `os.system(f"open {url}")` → `webbrowser.open(url)`. The old call was macOS-only and
  `os.system` is the wrong primitive for opening a URL. Bug fix.
- Console script entrypoint actually works.
- `print_*` methods move off `Message` and become renderer functions.

Everything else — including `--no-mha` semantics and the default MHA prompt — is
unchanged in this PR.

## Carried forward from the Phase 0/1 security review

Two blocking findings (H1 terminal-escape injection, H2 duplicate-header
collapse) were fixed in this PR. The rest were judged advisory and deferred —
recorded here so they are not lost. The reviewer's framing is worth keeping:
*the tool implicitly trusts the content of files it is explicitly designed to
distrust.*

**Do before Phase 2 starts — these get more expensive after, not less:**

- **M1 — a malformed `Date` or `charset` aborts the whole report.**
  `parsedate_to_datetime()` raises `ValueError` and `part.get_content()` raises
  `LookupError`, both outside the `try` in `parsers/eml.py`. Two bytes of
  attacker choice and the analyst gets no sender, no subject, no links. That is
  analysis evasion against an open-source tool. Degrade per-field, never abort.
  Same shape in `render/cli.py` — one bad field raises and suppresses the links
  and attachments sections entirely.
- **M2 — `parse_msg` reads lazy `extract_msg` properties outside its `try`.**
  `.header`, `.body`, `.recipients` et al. parse on first access, so the
  documented `Raises: ValueError` contract does not hold. An RTF-only `.msg`
  with malformed encapsulation raises `MalformedEncapsulatedRtf` straight out.
  Widen the `try` and pass the RTFDE error-tolerance flag.
- **M3 — two dependency manifests, and the loose one is what built the venv.**
  `requirements.txt` pins nothing; `poetry.lock` has already drifted (installed
  `cryptography 50.0.0` vs. locked `46.0.2`). `extract_msg` pulls `oletools`,
  `RTFDE`, `msoffcrypto-tool`, `lark` — all of which process attacker bytes.
  Collapse to one pinned, hashed manifest. Ties into the deferred
  packaging-tool decision above.
- **L2 — the egress gate is in `cli.py`, not in `egress.py`.** `send_to_mha()`
  egresses unconditionally; only the CLI checks. The module docstring promises
  Phase 3 can gate it with one flag, which would mislead whoever writes that
  route. Move the check inside as a keyword-only `allow_egress` with no default.

**Advisory:**

- **L1 — `webbrowser.open` is situationally, not inherently, safe.** On macOS it
  resolves to `MacOSXOSAScript`, which builds `open location "{url}"` and pipes
  it to `osascript`, escaping only `"`. Newlines are not escaped, so a dynamic
  URL would become an AppleScript-injection sink. Fine today because
  `MHA_SITE_URL` is a constant — pin that invariant with a scheme/control-char
  check before Phase 2 makes any URL dynamic.
- **L3 — the hook stack is a developer aid, not an enforced control.** Every
  check is a local git hook, defeated by `--no-verify` or a clone that never ran
  `pre-commit install`. There is no CI. Add a workflow running
  `pre-commit run --all-files` on PRs.
- **I1 — the parser API is path-based, which contradicts Phase 3's "nothing
  touches disk".** `parse_file(path)` invites a `POST /parse {"path": ...}`
  endpoint, and `os.path.exists` follows symlinks while the format check is on
  the name. Add `parse_bytes(data, fmt)` as the core and keep `parse_file` as a
  CLI-only wrapper. Both backends already accept bytes.
- **I2 — no size or time bounds on parsing.** Measured as linear and
  proportional (200k headers → 8.3s; no ReDoS in the URL regex; deep multipart
  raises `RecursionError`, already caught), so a byte cap genuinely suffices for
  Phase 3 rather than needing anything cleverer.
- **I3 — bandit's `--skip B101` is global, not tests-only.** Comment corrected;
  prefer a `[tool.bandit]` per-path config if asserts ever appear in `src/`.
- **Clipboard exposure is undisclosed egress.** `pyperclip.copy` leaves the full
  header block on the system clipboard indefinitely, readable by any process,
  and on macOS with Handoff it syncs to the operator's other Apple devices. The
  prompt does not say so. Worth saying, and worth clearing after a timeout.
- **Largest untested surface:** `extract_msg` reaching `oletools`, `RTFDE`,
  `msoffcrypto-tool` and `lark` on attacker bytes. Fuzzing `parse_msg` against
  malformed OLE containers is the highest-value follow-up, and is exactly what
  Phase 3's `SubprocessBackend` exists to contain.

## Deferred to Phase 2

- `analyze(headers: str) -> HeaderReport`: received-chain hops with per-hop delay,
  Authentication-Results (SPF/DKIM/DMARC/compauth, tolerant parse), Forefront/antispam
  code tables, ARC chain, raw remainder table.
- Findings layer: derived triage observations above the raw parse.
- **CLI flag inversion** (`--mha` opt-in, `--no-mha` deprecated no-op, version → 2.0.0).
  Held back deliberately: shipping a breaking CLI change before the local analyzer that
  replaces it would leave users with no substitute.
- Port the Forefront/antispam code→meaning tables from `github.com/microsoft/MHA`
  (MIT licensed — port with attribution, verified).
- Caveat to carry: `authres` has a known bug parsing Microsoft-set `compauth`
  (launchpad bug 1984112). Prefer a tolerant hand-rolled parser over a strict RFC 7601
  one — malformed headers are signal in hostile mail, not an error case.

## Deferred to Phase 3

FastAPI + Jinja2 + HTMX localhost UI implementing the six seams. Hard constraints:
never render the body as HTML, defang every URL, attachment metadata only, size caps
and parse timeouts, nothing touches disk.

## Deferred to Phase 4

`msgparse serve` entrypoint, Dockerfile (non-root), README rewrite around three modes.
