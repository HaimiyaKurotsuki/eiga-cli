# Task: Extension distribution and install UX
- **Status:** DONE
- **Created:** 2026-12-04
- **Completed:** 2026-12-05
- **Priority:** P2 (design + implementation plan)

## Objective
Define and implement a simple way for users to install/update/manage extensions (beyond manually cloning a folder next to the repo).

## Context (fresh-session)
- Current model works locally: `eiga-cli` loads extensions from `extensions_dir` (config), `--extensions-dir`, or `EIGA_EXTENSIONS_DIR`.
- Default dev config points to `../eiga-extensions`; install scripts create a default extensions dir but do not install extensions.
- Reference extensions live in `/home/karthi/Projects/eiga-extensions`.

## Scope
- Decide MVP distribution model (document tradeoffs):
  - local path/git clone (current)
  - `eiga-cli extensions install <git-url|path>` (copy/clone)
  - curated index/registry (later)
- Implement MVP (recommended): basic extension install/list/remove/update for local/git sources into extensions dir, with manifest validation.
- Define versioning/pinning expectations (extension version vs core API version; lock file optional).
- Update docs/install scripts/CLI help for the chosen workflow.

## Out of scope
- Full marketplace, signing, sandboxing, or auto-update daemon.
- Live/manual validation of third-party extension content.

## Acceptance criteria
- [x] A user can install extensions without manually editing source checkout paths.
- [x] Installed extensions are discoverable by `eiga-cli --list-extensions`.
- [x] API/version incompatibilities are reported clearly.
- [x] Docs include end-user install/update instructions.

## Decision
MVP is explicit user-driven install into the configured extensions directory:

- `eiga-cli extensions install <path-or-git-url> [--id ID] [--ref REF] [--force]`
- `eiga-cli extensions list [--json]`
- `eiga-cli extensions update <ID> | --all`
- `eiga-cli extensions remove <ID> [--force]`

Copies use a staging directory + swap so failed installs do not leave partial
extensions. Source/ref/version metadata is recorded in
`<extensions_dir>/.eiga-installed.json` (lightweight lock/record, optional).
A curated registry, signing and auto-update remain deferred.

## Implementation
- Added `eiga_cli/extensions/manager.py` — local/git acquisition, manifest and
  API validation before copy, atomic install/swap, list/update/remove, state
  file, built-in `extensions` CLI.
- `eiga_cli/extensions/loader.py` — exposed `api_compatible` for shared checks.
- `eiga_cli/extensions/registry.py` — `extensions` is a reserved core command.
- `eiga_cli/app.py`, `eiga_cli/cli.py` — route the built-in command before
  loading extension code and show it in global help.
- Added `docs/extension-distribution.md` (model tradeoffs, commands, versioning/
  pinning, security, troubleshooting) and updated README/docs/install scripts.
- Added `tests/test_extension_installer.py` (local, git, API mismatch, invalid
  manifest, force/update/remove, list statuses, CLI integration) and a reserved
  command test.

## Notes
- Keep MVP simple and safe (no arbitrary code execution beyond normal Python extension loading rules already present).
- Installer never imports extension modules; code runs only on normal load.
