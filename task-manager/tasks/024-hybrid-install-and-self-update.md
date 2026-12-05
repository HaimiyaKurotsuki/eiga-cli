# Task: Hybrid Install and Self-Update
- **Status:** TODO
- **Created:** 2026-12-06

## Objective
Add a hybrid install/update system: default to release-binary install with
`eiga-cli` self-update, and provide a managed source-install fallback (Termux,
unsupported platforms, contributors). Default updates track stable release tags
(not `main`) and preserve config/extensions/cache.

## Steps / Checklist

### Phase 0 — Decide and document install contract
- [ ] Define supported channels: `binary` (default), `source` (fallback/dev), package-manager (AUR etc., no self-update).
- [ ] Define support matrix: Linux x86_64/aarch64 + Windows x86_64 binaries; macOS/Termux source-only for now.
- [ ] Define update policy: latest stable release tag by default; explicit opt-in for pre/nightly/main ref.
- [ ] Define privilege model: user-level default (no sudo/admin); system/package installs are externally managed.
- [ ] Add `docs/installation.md` (install/update/uninstall/paths/troubleshooting) and link from `README.md`.

### Phase 1 — Standardize install layout and metadata
- [ ] Define canonical paths:
  - [ ] Linux: `~/.local/bin/eiga-cli` (shim/binary), managed payload `~/.local/share/eiga-cli/app`; keep XDG config/cache/data.
  - [ ] Windows: `%LOCALAPPDATA%\Programs\eiga-cli\` (+ bin on user PATH); config `%APPDATA%\eiga-cli`; cache/data `%LOCALAPPDATA%\eiga-cli`.
- [ ] Add install metadata (`install.json`): channel, version/tag/commit, source URL, install/exe paths, os/arch, managed_by, installed_at.
- [ ] Expose metadata in diagnostics (`eiga-cli --version` / `self info`) without making normal runs depend on it.
- [ ] Define ownership rules: self-update only for installer-managed `binary`/`source`; package-manager installs print the correct upgrade command.

### Phase 2 — Bootstrap installers (thin)
- [ ] Keep `install.sh`/`install.ps1` as entrypoints (or wrappers) with OS/arch detection (including Termux).
- [ ] Binary channel (default):
  - [ ] Resolve latest/pinned release asset for OS/arch.
  - [ ] Download to temp, verify SHA256/checksum (publish checksums in release).
  - [ ] Atomic install (`.new` -> smoke check -> rename); Windows-safe running-exe replacement.
  - [ ] Write `install.json`, create extensions dir, print PATH/next steps.
- [ ] Source channel (fallback/dev):
  - [ ] Require/locate `git` + `uv` (or Python+pip fallback); validate Python 3.10–3.13.
  - [ ] Clone/update managed app dir at pinned tag/commit (shallow).
  - [ ] `uv sync --no-dev` (Termux keeps libtorrent-skip logic); optional `--extra player-webview` when supported.
  - [ ] Create PATH launcher shim that runs the managed venv/project (no CWD dependency).
  - [ ] Write `install.json` with commit/tag/ref.
- [ ] Add uninstall mode/script: remove binary/shim + managed payload only; preserve config/cache/extensions by default; `--purge` removes data explicitly.

### Phase 3 — In-app self-management commands
- [ ] Add `self` command group: `self info`, `self check-update`, `self update`, `self uninstall` (friendly `update` alias optional).
- [ ] Implement `self check-update`: compare local version/commit to latest GitHub release tag and show release URL.
- [ ] Implement binary `self update`:
  - [ ] Select asset from OS/arch + metadata; refuse downgrade unless `--force`.
  - [ ] Download/verify, atomic swap with backup/rollback (`.old`), post-update smoke check.
  - [ ] Preserve config/extensions/cache.
- [ ] Implement source `self update`:
  - [ ] Only for managed source installs with `.git`.
  - [ ] `git fetch --tags`, resolve target (latest stable tag default, or explicit `--ref`), checkout/fast-forward.
  - [ ] Re-run dependency sync; relink launcher if needed; refuse dirty tree unless `--force`.
- [ ] Package-manager installs: detect and print manager-specific upgrade command (no self-mutation).
- [ ] Ensure update never overwrites user config or extension data except versioned, backed-up migrations.

### Phase 4 — Release/CI and packaging integration
- [ ] Keep PyInstaller release artifacts as update source of truth; publish `SHA256SUMS` with releases.
- [ ] Document stable asset-naming contract used by updater.
- [ ] Extend release workflow when ready (macOS targets) or document macOS source install.
- [ ] Update repo installers to bootstrap logic; keep maintainer `--build-from-source`/dev path.
- [ ] Update `PKGBUILD`/package docs to mark installs as externally managed (self-update disabled).
- [ ] Add `eiga-cli --version` (app version/channel/build metadata) alongside `--player-version`.

### Phase 5 — Migration, safety, and tests
- [ ] Migration for existing installs:
  - [ ] Detect/adopt old manual installs (no metadata) or guide reinstall.
  - [ ] Keep old scripts as wrappers for one release cycle with deprecation notice.
- [ ] Safety/rollback:
  - [ ] Backup before swap; provide rollback path/command.
  - [ ] Lock to prevent concurrent updater runs.
  - [ ] Network/verification failures must leave current install runnable.
- [ ] Tests/verification:
  - [ ] Unit tests for path/asset selection, metadata, version compare, manager detection.
  - [ ] Dry-run integration tests for installer/update (mock GitHub API/download/checksum).
  - [ ] CI smoke: install script on Linux/Windows, run `--version --help --list-extensions`, simulate update.
  - [ ] Manual checklist: fresh install, new-shell PATH, update, rollback, uninstall, Termux source install, Windows exe replacement.

## Notes
- Recommended default: **binary channel** (matches existing PyInstaller release artifacts and avoids Python/libtorrent/PyGObject build issues).
- Source-pull update is supported only for **managed source installs** (pinned tag/ref), not ad-hoc system copies.
- Do not make "pull latest commit into a random folder" the default update mechanism.

## Progress (2026-12-06, this session)
- Implemented core self-management (`eiga_cli/selfmanage/*`, `eiga_cli/self_cmd.py`), `--version`, and `self info/check-update/update/rollback/uninstall`.
- Rewrote `install.sh`/`uninstall.sh` for managed binary/source installs, checksum verification, dry-run/help, and prefix overrides.
- Rewrote `install.ps1`/`uninstall.ps1` with the same managed layout/options (PowerShell 5.1-shaped; not executed on real Windows here).
- Added `docs/installation.md`, updated `README.md`/`docs/README.md`/`docs/migration.md`.
- Updated `PKGBUILD` to mark pacman installs as externally managed.
- Updated release/CI smoke to include `--version` and installer dry-run checks.
- Added `tests/test_selfmanage.py` (20 tests). Full suite passes (`103 tests, OK`), `bump_version.py --check` passes, compileall passes.
- Not verified here: real Windows exe replacement, real macOS/Termux install, GitHub Actions run, live GitHub release download/update.
